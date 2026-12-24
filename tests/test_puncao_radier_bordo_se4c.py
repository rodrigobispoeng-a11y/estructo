"""SE.4c (D-2815): contorno da punção do pilar perto do bordo do radier. Oráculos: o desenho e os textos da punção do TQS V26.8.42 em dois radiers
(d = 56,5 cm, ρ = 0,16 %, C30), o EST-RADIER e o EST-RADIER-3 (`tools/obra_padrao_radier_tqs.py`)."""
from __future__ import annotations

import math

import pytest

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pp

D = 56.5
CANTO = {pp.DIREITA: 80.0, pp.INFERIOR: 80.0}
# pilar: (Fz, Mx, My característicos em tf e tf·m, bordos, {n: (u somado dos trechos, τSd)} no contorno a n·d, [(momento impresso em y, em x) a 2d, 4d, 6d])
TQS = {
    "P3": (66.48, -0.09, -0.07, {pp.INFERIOR: 80.0}, {2: (601.0, 0.42), 4: (951.1, 0.32)}, [(34.87, 0.07), (83.94, 0.07), (132.15, 0.07)]),
    "P4": (66.54, 0.10, -0.07, {pp.SUPERIOR: 80.0}, {2: (601.0, 0.42), 4: (951.1, 0.32)}, [(34.92, 0.07), (84.03, 0.07), (132.28, 0.06)]),
    "P5": (29.53, 0.23, -0.11, CANTO, {2: (383.8, 0.45), 4: (556.3, 0.38), 6: (732.9, 0.31)}, [(20.10, 20.44), (42.07, 42.40), (63.57, 63.92)]),
    "P6": (29.44, -0.22, -0.09, {pp.DIREITA: 80.0, pp.SUPERIOR: 80.0}, {2: (383.8, 0.45), 4: (556.3, 0.38), 6: (732.9, 0.31)},
           [(20.05, 20.36), (41.95, 42.26), (63.40, 63.70)]),
}
# EST-RADIER-3, pilar: (b, h, Fz, Mx, My, bordos, τSd no C, {n: (u, τSd)}, [(M em y, em x)] a 2d, 4d...)
# «faceado» com a face no bordo; P4 a 20 cm. P1 e P2 só a 2d: além disso, o desenho do TQS termina o contorno num vértice junto de x = 0
OUTROS = {
    "P1": (30, 60, 38.33, 3.84, 1.77, {pp.INFERIOR: 70, pp.ESQUERDA: 185}, 0.53, {2: (586.1, 0.26)}, [(19.90, 1.78)]),
    "P2": (60, 30, 38.80, -0.48, 3.64, {pp.SUPERIOR: 85, pp.ESQUERDA: 170}, 0.53, {2: (625.4, 0.22)}, [(18.56, 3.64)]),
    "P3 faceado": (40, 60, 99.13, 29.43, -0.73, {pp.INFERIOR: 0}, 2.46,
                   {2: (454.4, 1.12), 4: (809.6, 0.69), 6: (1164.6, 0.50), 8: (1519.6, 0.39), 10: (1874.8, 0.32)},
                   [(63.76, 0.73), (135.20, 0.73), (206.57, 0.74), (277.90, 0.73), (349.23, 0.74)]),
    "P4": (40, 40, 89.59, -7.26, -0.28, {pp.SUPERIOR: 20}, 1.39, {2: (474.4, 0.94), 4: (829.6, 0.59), 6: (1184.6, 0.42), 8: (1539.6, 0.33)},
           [(64.27, 0.28), (128.89, 0.28), (193.40, 0.28), (257.89, 0.29)]),
    "P5": (60, 40, 44.88, 3.83, 1.57, {pp.INFERIOR: 70, pp.DIREITA: 80}, 0.56,
           {2: (380.8, 0.67), 4: (555.6, 0.56), 6: (732.7, 0.46), 8: (910.0, 0.39), 10: (1087.6, 0.33)},
           [(29.86, 31.54), (63.12, 64.62), (95.84, 97.21), (128.36, 129.67), (160.81, 162.08)]),
    "P6": (40, 80, 52.20, -15.25, 0.64, {pp.SUPERIOR: 60, pp.DIREITA: 90, pp.INFERIOR: 660}, 0.54,
           {2: (392.8, 0.72), 4: (566.0, 0.62), 6: (742.8, 0.52), 8: (920.1, 0.44), 10: (1097.6, 0.38), 12: (882.7, 0.67)},
           [(32.41, 33.00), (70.99, 72.01), (109.01, 110.04), (146.83, 147.83), (184.57, 185.55), (164.55, 298.44)]),
}


@pytest.mark.parametrize("nome", OUTROS)
def test_pilares_retangulares_e_faceado(nome):
    """O corte a meia dimensão do pilar (a perpendicular ao bordo), o K da Tabela 19.2 por C1/C2 em cada direção e o contorno C, que no pilar
    faceado perde a face do bordo e metade das laterais."""
    b, h, fz, mx, my, bordo, tau_c, contornos, momentos = OUTROS[nome]
    e = calc.Entrada(calc.Pilar(nome, b, h), calc.Laje(h=60.0, dx=D, fck=30.0, rho_x=0.16, rho_y=0.16), [calc.Carregamento("1", fz, mx, -my)],
                     calc.ArmaduraPuncao(pp.STUD, 10.0), criterios=pp.Criterios(rho_das_barras=False), contorno_laje=_laje(b, h, bordo))
    r = calc.calcular(e)
    assert r.c.tau_sd == pytest.approx(tau_c, abs=0.0055)
    (esf,) = r.esforcos
    for (n, (u, tau)), impressos in zip(contornos.items(), momentos, strict=True):
        c = calc.avaliar_contorno(e, calc.montar_contorno(e, "C", n * D, D), esf, D, r.tau_rd1, "TRd1")
        m = {p.eixo: p.m_calc / 1400.0 for p in c.parcelas}
        assert c.u == pytest.approx(u, rel=0.002)
        assert c.tau_sd == pytest.approx(tau, abs=0.0055)
        assert (m["y"], m["x"]) == pytest.approx(impressos, rel=0.003, abs=0.02)


def _laje(b: float, h: float, bordo: dict) -> tuple:
    """O retângulo da laje no sistema do pilar b × h, com as distâncias das faces aos bordos; 100 m onde não há bordo."""
    e, d, i, s = (float(bordo.get(k, 1e4)) for k in (pp.ESQUERDA, pp.DIREITA, pp.INFERIOR, pp.SUPERIOR))
    x0, x1, y0, y1 = -b / 2 - e, b / 2 + d, -h / 2 - i, h / 2 + s
    return (x0, y0), (x1, y0), (x1, y1), (x0, y1)


def _entrada(nome: str) -> calc.Entrada:
    fz, mx, my, bordo = TQS[nome][:4]
    return calc.Entrada(calc.Pilar(nome, 40.0, 40.0), calc.Laje(h=60.0, dx=D, fck=30.0, rho_x=0.16, rho_y=0.16), [calc.Carregamento("1", fz, mx, -my)],
                        calc.ArmaduraPuncao(pp.STUD, 10.0), criterios=pp.Criterios(rho_das_barras=False), contorno_laje=_laje(40, 40, bordo))


@pytest.mark.parametrize("nome", TQS)
def test_contornos_como_os_do_tqs(nome):
    """Perímetro (os trechos do desenho são poligonais: 0,2 %), tensão nas duas casas impressas (com 1 tf = 10 kN, a conversão do TQS) e o momento no
    centro do contorno, M − F·e*."""
    e = _entrada(nome)
    r = calc.calcular(e)
    (esf,) = r.esforcos
    for n, (u, tau) in TQS[nome][4].items():
        c = calc.avaliar_contorno(e, calc.montar_contorno(e, "C", n * D, D), esf, D, r.tau_rd1, "TRd1")
        assert c.u == pytest.approx(u, rel=0.002)
        assert c.tau_sd == pytest.approx(tau, abs=0.0055)
    for n, momentos in zip((2, 4, 6), TQS[nome][5]):
        (parcelas,) = calc.parcelas_momento(e, calc.montar_contorno(e, "C", n * D, D), esf, D)
        m = {p.eixo: p.m_calc / 1400.0 for p in parcelas}                     # tf·m característico
        assert (m["y"], m["x"]) == pytest.approx(momentos, rel=0.003, abs=0.02)
    assert r.tau_rd1 == pytest.approx(0.35, abs=0.005) and r.tau_rd2 == pytest.approx(5.09, abs=0.005)


@pytest.mark.parametrize("nome, tau", [("P3", 1.03), ("P4", 1.03), ("P5", 0.46), ("P6", 0.46)])
def test_contorno_c_com_as_quatro_faces(nome, tau):
    """O pilar recuado apoia pelas quatro faces, 160 cm, e o momento não entra: FSd ÷ (u0·d)."""
    r = calc.calcular(_entrada(nome))
    assert r.c.u == pytest.approx(160.0) and r.c.tau_sd == pytest.approx(tau, abs=0.0055)


@pytest.mark.parametrize("nome, as_", [("P3", 5.76), ("P4", 5.76), ("P5", 4.56), ("P6", 4.52)])
def test_armadura_de_um_contorno(nome, as_):
    """A As somada dos trechos a 2d, com sr = 0,75d. Tolerância de 5 %, a do aço da obra-padrão: τSd impresso com duas casas."""
    e = _entrada(nome)
    r = calc.calcular(e)
    base = calc.parcela_concreto(r.ke, r.rho, 30.0)
    calculada = (r.c1.tau_sd - 0.10 * base) * r.c1.u * D / (1.5 / 0.75 * r.armadura.fywd)
    assert calculada == pytest.approx(as_, rel=0.05)


def test_corte_no_bordo_a_mao():
    """Quadrado de 40 com o contorno a 100 e o bordo de baixo a 80 da face: a reta fica a 60 da face e corta os dois arcos de baixo em
    asen(0,6). Sobram três faces, dois quadrantes e os dois pedaços."""
    inteiro = geo.contorno_retangular(40.0, 40.0, 100.0)
    c = geo.cortar_no_bordo(inteiro, _laje(40, 40, {pp.INFERIOR: 80}), 40.0, 40.0)
    assert c.comprimento == pytest.approx(3 * 40.0 + 100.0 * math.pi + 2 * 100.0 * math.asin(0.6))
    assert c.centroide[0] == pytest.approx(0.0, abs=1e-6) and c.centroide[1] > 0.0
    # o pilar no meio da laje fica com o contorno inteiro
    assert geo.cortar_no_bordo(inteiro, _laje(40, 40, {}), 40.0, 40.0).comprimento == pytest.approx(inteiro.comprimento)


def test_pilar_girado_e_corte_pelo_lado_real():
    """Bordo a 45° do pilar de 40, a 120 do centro (x + y = −120√2). A meia dimensão do pilar nessa direção é 20√2: a reta do corte é
    x + y = −120√2 + 40 = −129,7. O contorno a 113 tem as faces em x = −133 e y = −133: o corte cai nelas em 3,3 e tira o quadrante do canto
    e 23,3 de cada face."""
    n, longe = 120.0 * math.sqrt(2.0), 1e4
    inteiro = geo.contorno_retangular(40.0, 40.0, 113.0)
    c = geo.cortar_no_bordo(inteiro, [(-n + longe, -longe), (longe, longe), (-longe, -n + longe)], 40.0, 40.0)
    corte = 133.0 - (n - 40.0)
    assert corte == pytest.approx(3.29, abs=0.01)
    assert c.comprimento == pytest.approx(inteiro.comprimento - 113.0 * math.pi / 2.0 - 2.0 * (20.0 + corte))


def test_laje_em_l_com_canto_reentrante():
    """O contorno que passa pelo canto reentrante perde o que cai fora da laje: conferido ponto a ponto, a 1 cm."""
    laje = [(-550.0, -250.0), (850.0, -250.0), (850.0, 150.0), (150.0, 150.0), (150.0, 550.0), (-550.0, 550.0)]
    c = geo.cortar_no_bordo(geo.contorno_retangular(40.0, 40.0, 226.0), laje, 40.0, 40.0)
    for p in c.pecas:
        for i in range(101):
            x, y = p.ponto(i / 100.0)
            assert not (x > 130.01 and y > 130.01) and y > -230.01
    # a reta de baixo (−230) tira a face de baixo e as pontas dos dois arcos; em cima, o quadrante do canto reentrante sai entre as
    # retas x = 130 e y = 130, a 110 do centro do arco
    pontas = 2.0 * (math.pi / 2.0 - math.asin(210.0 / 226.0))
    reentrante = math.pi / 2.0 - 2.0 * math.asin(110.0 / 226.0)
    assert c.comprimento == pytest.approx(3 * 40.0 + 226.0 * (2.0 * math.pi - pontas - reentrante))


@pytest.mark.parametrize("contorno_aberto", [True, False])
def test_radier_do_tqs_do_lancamento_a_puncao(contorno_aberto):
    """EST-RADIER-3 inteiro no Estructo: τSd a 2d do TQS nos pilares que pedem armadura. Confere os sinais e a geometria no fluxo inteiro, não a
    precisão (essa é a dos testes acima, com as ações e o d do TQS). Aqui o d é o das barras reais, 54,2 contra 56,5 cm, e τSd varia com cerca de 1/d²
    (o contorno está a 2d): 8,7 %, mais 2 % dos esforços: 11 %. Com o critério em «Não», volta o u* da 19.5.2.3."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes import radier as ra
    from estructo.modelo import Criterio
    from tools.obra_padrao_radier_tqs import projeto_radier_bordo
    proj = projeto_radier_bordo()
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("puncao_radier_contorno_aberto", contorno_aberto, "edifício", ed.id))
    (r,) = ra.do_edificio(proj, ed, pm.portico_resolvido(proj, ed, "radier"))
    tau = [p.resultado.c1.tau_sd for p in r.puncao]
    if contorno_aberto:
        assert tau[2:] == pytest.approx([1.12, 0.94, 0.67, 0.72], rel=0.11)
    else:
        assert all(p.entrada.contorno_laje is None for p in r.puncao) and tau[2] < 0.6
