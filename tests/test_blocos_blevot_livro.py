"""Q.5a2: B1 Blévot contra exemplo de livro com página (bibliografia técnica robusta, D-208).

Oráculo: KIMURA, A. E.; PARSEKIAN, G. A.; ALMEIDA, L. C.; HAMPSHIRE, S. (ed.). Estruturas de Concreto Armado,
volume 2. 1ª ed. São Paulo: IBRACON/ABECE, 2023. Cap. B14 (Fundações), 14.4.7.1 «Exemplo Numérico A», p. 405–408
(geometria na figura 14.69, p. 406; modelo clássico de Blévot e Frémy na p. 408).

Dados do livro: bloco de 2 estacas Ø 40 cm, entre eixos 120 cm, pilar 40 × 40 cm, d = 53,7 cm, fck = 30 MPa,
Fk = 694 kN, γf = 1,4 e γn = 1,1 → Fd = 1068,76 kN. Resultados impressos (p. 408): θ = 47,04°, Zd = 497,56 kN,
σ junto ao pilar = 1,24 kN/cm² (limite 1,60), σ junto à estaca = 0,79 kN/cm² (limite 1,35); p. 407: fcd1 = 1,60 e
fcd3 = 1,35 kN/cm². As tensões do livro vêm TRUNCADAS a 2 casas (fcd3 = 0,72·0,88·3,0/1,4 = 1,3577 sai 1,35;
σ pilar = 1,2462 sai 1,24): a conferência aceita [impresso, impresso + 0,01).
"""
import math

import pytest

from estructo.fundacoes.blocos.bielas import blevot

KN_CM2 = 1.0e4          # 1 kN/cm² = 10 000 kPa


def _ibracon():
    fd = 1.4 * 1.1 * 694.0
    # o exemplo da p. 408 não aplica o fator 1,15 da eq. 14.67 (p. 398) do próprio livro (Q.5k8)
    return blevot(2, fd, e=1.20, ap=0.40, d=0.537, Ap=0.40 * 0.40, Ae=math.pi * 0.20 ** 2, fck=30.0, fator_2=1.0)


def test_forca_de_calculo_do_exemplo():
    assert 1.4 * 1.1 * 694.0 == pytest.approx(1068.76, abs=0.005)


def test_angulo_e_tirante_do_ibracon_p408():
    r = _ibracon()
    assert r.theta == pytest.approx(47.04, abs=0.005)
    assert r.tirante_lado == pytest.approx(497.56, abs=0.005)
    assert r.tirante_lado / 43.48 == pytest.approx(11.4, abs=0.05)          # As = Zd/fyd, cm² (fyd 43,48 kN/cm²)


def _truncado(valor, impresso):
    return impresso <= valor < impresso + 0.01


def test_tensoes_nas_bielas_do_ibracon_p408():
    r = _ibracon()
    assert _truncado(r.sigma_pilar / KN_CM2, 1.24)
    assert _truncado(r.sigma_estaca / KN_CM2, 0.79)
    assert _truncado(r.limite_pilar / KN_CM2, 1.60)
    assert _truncado(r.limite_estaca / KN_CM2, 1.35)
    assert r.sigma_pilar < r.limite_pilar and r.sigma_estaca < r.limite_estaca     # «ok!» nas duas, como no livro


# ------------------------------------------------------------------------------- 3 e 4 estacas: equações do livro
# Mesmo livro, 14.4.4 (p. 399–400, eq. 14.76 a 14.81) e 14.4.5 (p. 401–402, eq. 14.88 a 14.93). O livro não traz
# exemplo numérico de 3 e 4 estacas: o caso abaixo é calculado à mão pelas equações impressas, com ℓ = 1,20 m,
# ap = 0,40 m, d = 0,80 m, Fd = 2000 kN, pilar 40 × 40, estacas Ø 40, fck 30 MPa.
L, AP, D, FD = 1.20, 0.40, 0.80, 2000.0
AE = math.pi * 0.20 ** 2


def test_tres_estacas_eq_14_76_a_14_81():
    r = blevot(3, FD, e=L, ap=AP, d=D, Ap=AP * AP, Ae=AE, fck=30.0)
    tg = D / (L * math.sqrt(3) / 3 - 0.3 * AP)                       # eq. 14.76: 0,8/0,572820 = 1,396600
    th = math.atan(tg)
    assert r.theta == pytest.approx(math.degrees(th), abs=1e-9)
    assert r.theta == pytest.approx(54.396, abs=0.001)
    s2 = math.sin(th) ** 2
    assert r.sigma_pilar == pytest.approx(FD / (AP * AP * s2))        # eq. 14.80
    assert r.sigma_estaca == pytest.approx(FD / (3 * AE * s2))        # eq. 14.81
    # eq. 14.79, tirante paralelo ao lado: Zd = Fd/(9d)·(ℓ − ap/2) = 2000/7,2 × 1,000 = 277,78 kN. O código fecha o
    # equilíbrio do nó com o mesmo braço da eq. 14.76 (0,3·ap na direção da estaca → 0,3·√3·ap = 0,5196·ap no lado):
    # 2000/7,2 × (1,2 − 0,20785) = 275,60 kN, 0,8 % abaixo do livro, que arredonda o termo para ap/2 (D-701).
    zd_livro = FD / (9 * D) * (L - AP / 2)
    assert zd_livro == pytest.approx(277.78, abs=0.005)
    assert r.tirante_lado == pytest.approx(FD / (9 * D) * (L - 0.3 * math.sqrt(3) * AP))
    assert r.tirante_lado == pytest.approx(275.60, abs=0.005)
    assert 0.99 < r.tirante_lado / zd_livro < 1.0


def test_quatro_estacas_eq_14_88_a_14_93():
    r = blevot(4, FD, e=L, ap=AP, d=D, Ap=AP * AP, Ae=AE, fck=30.0)
    tg = D / (L * math.sqrt(2) / 2 - AP * math.sqrt(2) / 4)          # eq. 14.88: 0,8/0,707107 = 1,131371
    th = math.atan(tg)                                                # 48,527°
    assert r.theta == pytest.approx(48.527, abs=0.001)
    s2 = math.sin(th) ** 2
    assert r.sigma_pilar == pytest.approx(FD / (AP * AP * s2))        # eq. 14.92
    assert r.sigma_estaca == pytest.approx(FD / (4 * AE * s2))        # eq. 14.93
    assert r.tirante_lado == pytest.approx(FD / (8 * D) * (L - AP / 2))   # eq. 14.91: 2000/6,4·1,0 = 312,5 kN
    assert r.tirante_lado == pytest.approx(312.5)
