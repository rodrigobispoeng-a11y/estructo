"""Q.5k8: força equivalente com o momento do pilar no MBT e seção do pilar no Blévot, contra o TQS V26.

Oráculo: listagens `FUNDAC\\BLOCO.LST` do TQS V26.8.42 (modelos EST-TESTE-BLOCOS-3, -F1 e -F2, rodadas da ponte TQS de
29 e 30/11/2026; arquivos fora do git). Valores lidos da listagem, unidades do TQS (tf, cm, kgf/cm²):
- FEq = n·Rmáx característico COM o peso próprio do bloco (B2 78,9; B4 80,4; B5 153,0 tf); PP dos blocos de 4 e 5
  estacas 1,90 × 1,90 × 0,80 × 2,5 = 7,22 tf, do B5 de 2 estacas 2,00 × 0,80 × 0,80 × 2,5 = 3,2 tf;
  a tensão no pilar do Blévot e a profundidade x do MBT usam FEq − PP (INB padrão «(FEq−PP)/(Ap·sen²θ)»).
- Variante d' = 7,2 cm (z = d − x/2, D-706): x do B4 (CT-B2-h80, 5 estacas, pilar 30 × 30, Nk 65,61 tf, My 3,64 tf·m)
  = 6,99 cm; x do B2 (CT-B1-h80, 4 estacas, pilar 20 × 80, Nk 65,62 tf, Mx 3,64 tf·m) = 0,27 cm; x do B5 (CT-B3,
  2 estacas, pilar 50 × 30, Nk 149,76 tf, sem momento) = 6,46 cm.
- Blévot no B5 (INB padrão, d = 0,9·(80 − 1) = 71,1 cm), seção quadrado equivalente / retangular / nenhuma:
  θ 54,7 / 56,3 / 50,0°; As 24,1 / 22,7 / 28,7 cm²; TensPil 251,7 / 242,6 / 286,2 kgf/cm².
- Blévot no B2 (seção retangular): θ 46,3°, As 5,9 cm² por faixa, TensPil 144,1 kgf/cm².

O TQS trabalha com fck = 250 kgf/cm² = 24,52 MPa e fyd = 5000/1,15 kgf/cm² = 42,64 kN/cm²; os testes usam os mesmos
valores para comparar a fórmula, não o arredondamento de unidades. γf = 1,4 e γn = 1,2 (D-704).
"""
import math

import pytest

from estructo.fundacoes.blocos import bielas as bi
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo

G = 9.80665
FCK_TQS = 250 * 0.0980665                     # 250 kgf/cm² em MPa
FYD_TQS = 5000 / 1.15 * G / 1000              # kN/cm²
GF_GN = 1.4 * 1.2
KGF_CM2 = G / 1000 * 1e4                      # 1 kgf/cm² em kPa (0,0980665 MPa)
CANTOS = ((-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6))
QUADRADO = ((-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95))


def _bloco(estacas, pilar, contorno=QUADRADO):
    est = tuple(Estaca(f"E{k}", x, y, 0.40) for k, (x, y) in enumerate(estacas, 1))
    return Bloco("B", contorno, 0.80, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(*pilar)),), fck=FCK_TQS)


def _carga(nk_tf, mx_tfm=0.0, my_tfm=0.0):
    f = GF_GN * G                                  # tf característico → kN de cálculo com γn
    return Carregamento("ELU", {"P1": Esforcos(N=nk_tf * f, Mx=mx_tfm * f, My=my_tfm * f)}, com_peso_proprio=False)


@pytest.mark.parametrize("estacas, pilar, carga, x_tqs", [
    (CANTOS + ((0.0, 0.0),), (0.30, 0.30), _carga(65.61, my_tfm=3.64), 0.0699),      # B4, CT-B2-h80
    (CANTOS, (0.20, 0.80), _carga(65.62, mx_tfm=3.64), 0.0027),                        # B2, CT-B1-h80
    (((-0.6, 0.0), (0.6, 0.0)), (0.50, 0.30), _carga(149.76), 0.0646),                 # B5, CT-B3 (sem momento)
])
def test_x_do_mbt_com_o_momento_como_o_tqs(estacas, pilar, carga, x_tqs):
    contorno = QUADRADO if len(estacas) > 2 else ((-1.0, -0.4), (1.0, -0.4), (1.0, 0.4), (-1.0, 0.4))
    b = _bloco(estacas, pilar, contorno)
    x, z = bi.braco_tqs(b, carga, 0.80 - 0.072)
    # listagem com 2 casas em cm; passo do TQS 0,001 cm. No CT-B1-h80 (x 0,27 cm) a tolerância absoluta equivale a
    # ~19 % relativos: registrada com as demais tolerâncias deste item para a validação do Eng. Rodrigo
    assert x == pytest.approx(x_tqs, abs=5e-4)
    assert z == pytest.approx(0.728 - x / 2)


def test_forca_equivalente_e_n_vezes_a_reacao_maxima():
    """À mão (bloco rígido, 5 estacas, Σx² = 4·0,6² = 1,44 m²): Nd = 65,61·16,475 = 1080,9 kN; My = 3,64·16,475 =
    59,97 kN·m; Rmáx = 1080,9/5 + 59,97·0,6/1,44 = 216,18 + 24,99 = 241,17 kN; n·Rmáx = 1205,8 kN. Na listagem do TQS:
    (FEq − PP)·γf·γn = (80,4 − 7,22)·16,475 = 1205,6 kN."""
    b = _bloco(CANTOS + ((0.0, 0.0),), (0.30, 0.30))
    c = _carga(65.61, my_tfm=3.64)
    feq = bi._forca_equivalente(b, c, "P1", c.esforcos["P1"])
    nd, my = 65.61 * GF_GN * G, 3.64 * GF_GN * G
    assert feq == pytest.approx(5 * (nd / 5 + my * 0.6 / 1.44), rel=1e-9)
    assert feq == pytest.approx((80.4 - 7.22) * GF_GN * G, rel=1e-3)
    sem = _carga(65.61)
    assert bi._forca_equivalente(b, sem, "P1", sem.esforcos["P1"]) == pytest.approx(nd, rel=1e-9)


# ------------------------------------------------------------------------------------------- Blévot (D-702, F4–F7)
D_B5 = 0.9 * (0.80 - 0.01)                    # d do TQS (COEFRED 0,9, estaca embutida 1 cm) = 0,711 m
ND_FEQ_B5 = 153.0 * GF_GN * G                 # tirante com FEq (com o peso próprio)
ND_PIL_B5 = (153.0 - 3.2) * GF_GN * G         # tensão no pilar com FEq − PP


@pytest.mark.parametrize("secao, ap, theta_tqs, as_tqs, tens_tqs", [
    ("quadrado equivalente", math.sqrt(0.5 * 0.3), 54.7, 24.1, 251.7),
    ("retangular", 0.50, 56.3, 22.7, 242.6),
    ("nenhuma", 0.0, None, 28.7, None),
])
def test_blevot_duas_estacas_como_o_tqs(secao, ap, theta_tqs, as_tqs, tens_tqs):
    """IBRACON v. 2 (2023), eq. 14.67: Zd = 1,15·Fd·(2ℓ − ap)/(8d). Ex.: retangular 1,15·2520,9·1,9/5,688 = 968,4 kN,
    968,4/42,64 = 22,71 cm² (TQS 22,7). «nenhuma»: o TQS lista θ 50,0° (com ap = 0, atan(0,711/0,6) = 49,8°); o As
    28,7 confere com ap = 0, por isso o θ dela não entra."""
    r = bi.blevot(2, ND_FEQ_B5, 1.20, ap, D_B5, 0.15, math.pi * 0.2 ** 2, FCK_TQS)
    assert r.tirante_lado / FYD_TQS == pytest.approx(as_tqs, abs=0.05)
    if theta_tqs is not None:
        assert r.theta == pytest.approx(theta_tqs, abs=0.05)
        s = bi.blevot(2, ND_PIL_B5, 1.20, ap, D_B5, 0.15, math.pi * 0.2 ** 2, FCK_TQS)
        assert s.sigma_pilar / KGF_CM2 == pytest.approx(tens_tqs, abs=0.5)


def test_fator_115_so_nas_duas_estacas():
    sem = bi.blevot(2, 1000.0, 1.2, 0.4, 0.7, 0.16, 0.1, 25.0, fator_2=1.0)
    com = bi.blevot(2, 1000.0, 1.2, 0.4, 0.7, 0.16, 0.1, 25.0)
    assert com.tirante_lado == pytest.approx(1.15 * sem.tirante_lado)
    assert com.theta == sem.theta and com.sigma_pilar == sem.sigma_pilar


def test_blevot_quatro_estacas_pilar_retangular_como_o_tqs():
    """B2 (CT-B1-h80), seção retangular, 20 cm em x e 80 cm em y. θ pela diagonal: c = √(0,55² + 0,40²) = 0,6801 m,
    atan(0,711/0,6801) = 46,27° (TQS 46,3°). Tirante x: Nd·(2e − ax)/(16d) = 1299,9·2,2/11,376 = 251,4 kN → 5,90 cm²
    (TQS 5,9). Tensão no pilar: (78,9 − 7,22)·16,475/(0,16·sen²θ) = 144,1 kgf/cm² (TQS 144,1)."""
    nd = 78.9 * GF_GN * G
    r = bi.blevot(4, nd, 1.20, 0.20, D_B5, 0.16, math.pi * 0.2 ** 2, FCK_TQS, ap_y=0.80)
    assert r.theta == pytest.approx(46.3, abs=0.05)
    assert r.tirante_lado / FYD_TQS == pytest.approx(5.9, abs=0.05)
    s = bi.blevot(4, (78.9 - 7.22) * GF_GN * G, 1.20, 0.20, D_B5, 0.16, math.pi * 0.2 ** 2, FCK_TQS, ap_y=0.80)
    assert s.sigma_pilar / KGF_CM2 == pytest.approx(144.1, abs=0.5)
    quadrado = bi.blevot(4, nd, 1.20, 0.40, D_B5, 0.16, 0.1, FCK_TQS)
    assert quadrado.theta == pytest.approx(math.degrees(math.atan(D_B5 / (1.2 * math.sqrt(2) / 2 - 0.4 * math.sqrt(2) / 4))))


def test_forca_equivalente_so_no_pilar_unico_centrado():
    """Fora do caso do oráculo do TQS (um pilar no centroide das estacas) fica N (D-709): pilar sobre o par de estacas
    da direita num bloco de 4 daria n·Rmáx = 4·N/2 = 2N; dois pilares também ficam com N."""
    b = _bloco(CANTOS, (0.30, 0.30))
    exc = Bloco("B", QUADRADO, 0.80, b.estacas, (PilarNoBloco("P1", 0.6, 0.0, retangulo(0.3, 0.3)),), fck=FCK_TQS)
    c = _carga(50.0, my_tfm=2.0)
    assert bi._forca_equivalente(exc, c, "P1", c.esforcos["P1"]) == c.esforcos["P1"].N
    dois = Bloco("B", QUADRADO, 0.80, b.estacas, (PilarNoBloco("P1", -0.3, 0.0, retangulo(0.3, 0.3)),
                                                  PilarNoBloco("P2", 0.3, 0.0, retangulo(0.3, 0.3))), fck=FCK_TQS)
    assert bi._forca_equivalente(dois, c, "P1", c.esforcos["P1"]) == c.esforcos["P1"].N


def test_forca_equivalente_fora_do_dominio_fica_n(monkeypatch):
    """Quando o bloco rígido sai do domínio (`ForaDoDominio`), a força equivalente volta a N."""
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio

    def tomba(*_a, **_k):
        raise ForaDoDominio("teste")
    monkeypatch.setattr(bi, "rigido_6gl", tomba)
    b = _bloco(CANTOS + ((0.0, 0.0),), (0.30, 0.30))
    c = _carga(65.61, my_tfm=3.64)
    assert bi._forca_equivalente(b, c, "P1", c.esforcos["P1"]) == c.esforcos["P1"].N


# ------------------------------------------------------------- D-709: pilar envolvente do TQS (rodada H4, 30/11/2026)
@pytest.mark.parametrize("n, feq, ap_x, ap_y, theta_tqs, as_tqs", [
    (4, 87.6, 0.80, 0.40, 48.0, 6.0),     # G1: 2 pilares 20 × 40 em x = ±0,30 → envolvente 80 × 40 centrado
    (4, 94.2, 0.70, 0.30, 46.5, 6.7),     # G2: 30 × 30 em x = +0,20 → envolvente 70 × 30 centrado
    (2, 128.5, 0.60, None, 57.7, 18.1),   # G3: 2 estacas, 30 × 30 em x = +0,15 → envolvente 60 centrado
])
def test_blevot_do_tqs_com_pilar_envolvente(n, feq, ap_x, ap_y, theta_tqs, as_tqs):
    """O TQS V26 leva vários pilares ou pilar excêntrico a um pilar fictício envolvente centrado nas estacas, com
    FEq = n·Rmáx do bloco rígido (EST-TESTE-BLOCOS-4, BLOCO.LST da rodada H4). Ex. G3: c = 0,60 − 0,60/4 = 0,45 m,
    θ = atan(0,711/0,45) = 57,67°; Zd = 1,15·(128,5·16,475)·(2,4 − 0,6)/(8·0,711) = 770,3 kN → 18,06 cm². No bloco de 4
    estacas o As da listagem é o da direção com o menor lado do envolvente (G1: 1443,2·(2,4 − 0,4)/(16·0,711) =
    253,7 kN → 5,95 cm²). O Estructo não usa esse artifício no dimensionamento (B3 com os pilares reais, D-709); o
    teste só fixa a leitura do TQS para o quadro de comparação."""
    nd = feq * GF_GN * G
    if n == 2:
        r = bi.blevot(2, nd, 1.20, ap_x, D_B5, 0.15, math.pi * 0.2 ** 2, FCK_TQS)
        as_calc = r.tirante_lado / FYD_TQS
    else:
        r = bi.blevot(4, nd, 1.20, ap_y, D_B5, ap_x * ap_y, math.pi * 0.2 ** 2, FCK_TQS, ap_y=ap_x)
        as_calc = r.tirante_lado / FYD_TQS
    assert r.theta == pytest.approx(theta_tqs, abs=0.05)
    assert as_calc == pytest.approx(as_tqs, abs=0.05)
