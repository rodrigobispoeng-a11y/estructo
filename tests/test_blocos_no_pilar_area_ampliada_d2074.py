"""D-2074 (Eng. Rodrigo, 12/12/2026): tensão da biela junto ao pilar na área ampliada de Fusco, como o TQS
(«VERIFICAÇÃO DA COMPRESSÃO NA ÁREA AMPLIADA [MÉTODO FUSCO]» no FUNDAC/BLOCO.LST).

Oráculos:
1. Listagem do TQS V26 da OBRA-7, bloco B5 (arquivo fora do git): 4 estacas ø60, bloco 270 × 270 × 140, pilar
   120 × 30, fck 400 kgf/cm², FN 462,5 tf, «Ac,amp = 13598,40 cm²», «X = 25,00 cm», TensLimP 204,0 kgf/cm².
   (a + 2x)(b + 2x)·0,20·fcd = γn·γf·FN: 1,2·1,4·462,53 tf = 777,05 tf; 0,20·400/1,4 = 57,143 kgf/cm²
   → Ac,amp = 13 598 cm²; x = (−(a+b)·2 + √(4(a+b)² − 16(ab − A)))/8 = 25,0 cm.
2. À mão, bloco de 4 estacas em (±0,6; ±0,6), pilar 40 × 40, N = 2000 kN, fck 30: ΣV = N = 2000 kN (equilíbrio
   vertical). Nós do pilar a 0,775635 m e das estacas a 0,0625 m (geometria do modelo): z = 0,713135 m; distância
   em planta 0,5·√2 = 0,707107 m; sen²θ = 0,713135²/(0,713135² + 0,707107²) = 0,508562/1,008562 = 0,504245.
   0,20·fcd = 0,20·30/1,4·1000 = 4285,71 kPa; (0,4 + 2x)² = 2000/4285,71 = 0,466667 m² (lado 0,68313 < 0,85·2,0);
   σ = 2000/(0,466667·0,504245) = 8499,3 kPa ≤ fcd1 = 0,85·0,88·21 428,6 = 16 028,6 kPa."""
import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import fusco as fu
from estructo.fundacoes.blocos import nos as vn
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.criterios import parametros

KGF = 0.0980665                      # 1 kgf/cm² em MPa


def test_area_ampliada_do_b5_da_obra7_igual_ao_tqs():
    fck = 400 * KGF
    nd = 1.4 * 462.53 * 9.80665                                   # kN
    x = fu.x_tqs_b(1.20, 0.30, nd, fck)                           # γn 1,2 do TQS
    assert x * 100 == pytest.approx(25.00, abs=0.01)
    assert (1.20 + 2 * x) * (0.30 + 2 * x) * 1e4 == pytest.approx(13598.40, rel=2e-4)


def _bloco():
    est = tuple(Estaca(f"E{k}", x, y, 0.4) for k, (x, y) in enumerate(((-0.6, -0.6), (0.6, -0.6), (0.6, 0.6),
                                                                         (-0.6, 0.6)), 1))
    return Bloco("B", ((-1, -1), (1, -1), (1, 1), (-1, 1)), 0.8, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.4, 0.4)),), fck=30)


def test_tensao_na_area_ampliada_a_mao():
    b = _bloco()
    car = Carregamento("ELU", {"P1": Esforcos(N=2000.0)}, com_peso_proprio=False)
    res = bt.resolver(bt.montar(b, car, bt.rigido_6gl(b, car), **parametros().trelica(b)), b)
    assert vn.tensoes_area_ampliada(res, b)["P1"] == pytest.approx(8499.3, rel=1e-4)
    v = vn.verificar(res, b)
    for k in range(1, 5):
        no = v.no(f"P1.{k}")
        assert no.sigma == pytest.approx(8499.3, rel=1e-4)
        assert no.limite == pytest.approx(16028.6, rel=1e-4)
    quarto = vn.verificar(res, b, no_pilar="quarto do pilar")
    assert quarto.no("P1.1").sigma > v.no("P1.1").sigma                # a verificação antiga segue como opção
    with pytest.raises(ValueError):
        vn.verificar(res, b, no_pilar="outra")


def test_criterio_padrao_e_a_area_ampliada():
    assert parametros().no_pilar == vn.NO_PILAR[0]
    assert parametros().ancoragem()["no_pilar"] == vn.NO_PILAR[0]


def test_pilar_em_l_usa_o_quadrado_de_mesma_area():
    """Pilar em L de 0,6 × 0,6 com abas de 0,2 (A = 0,6·0,2 + 0,4·0,2 = 0,20 m²): a e b = √0,20 = 0,4472 m, não a caixa
    de 0,6 × 0,6 (que ampliaria a área). Retângulo 0,2 × 0,6 girado 30°: lados próprios 0,2 e 0,6."""
    em_l = ((0, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0, 0.6))
    a, b, la, lb = vn._lados_pilar(PilarNoBloco("P", 0, 0, em_l), 2.0, 3.0)
    assert (a, b, la, lb) == pytest.approx((0.447214, 0.447214, 2.0, 2.0), rel=1e-5)
    a, b, la, lb = vn._lados_pilar(PilarNoBloco("P", 0, 0, retangulo(0.2, 0.6), rotacao=30.0), 2.0, 3.0)
    assert (a, b, la, lb) == pytest.approx((0.2, 0.6, 2.0, 2.0))
    a, b, la, lb = vn._lados_pilar(PilarNoBloco("P", 0, 0, retangulo(0.2, 0.6), rotacao=90.0), 2.0, 3.0)
    assert (a, b, la, lb) == pytest.approx((0.6, 0.2, 2.0, 3.0))
