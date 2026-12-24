"""SE.2: capacidade de carga. Oráculos: contas à mão no perfil uniforme de areia argilosa com N = 15."""
import math

import pytest

from estructo.fundacoes import kv_nspt
from estructo.fundacoes.estacas.calculadora import CamadaSolo
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.interacao import capacidade as cp
from estructo.fundacoes.interacao import profundas
from estructo.fundacoes.interacao.perfis import Perfil

AREA, PERIMETRO = math.pi * 0.20 ** 2, math.pi * 0.40


def furo(n=15.0, fim=25, solo="Areia argilosa", **k):
    return Perfil("SP-01", (CamadaSolo(0.0, float(fim), solo),), tuple((float(z), float(n)) for z in range(1, fim + 1)), **k)


def estaca(**k):
    return cp.estaca(furo(), pm.HELICE, 0.40, 1.0, 10.0, **k)


def test_aoki_e_velloso_com_f1_3_e_f2_3_8():
    """K = 600 kPa, α = 3 %: ponta 600·15/3,0 = 3000 kPa; atrito 0,03·600·15/3,8 = 71,053 kPa em 10 m."""
    c = estaca()
    assert c.metodo == pm.AOKI
    assert c.ponta == pytest.approx(3000.0 * AREA)
    assert c.atrito == pytest.approx(71.0526 * PERIMETRO * 10.0, rel=1e-5)
    assert c.solo == pytest.approx((c.ponta + c.atrito) / 2.0)
    assert estaca(fs=2.5).solo == pytest.approx((c.ponta + c.atrito) / 2.5)
    # tração: 0,7 do atrito ÷ 2
    assert c.tracao == pytest.approx(0.35 * c.atrito)


def test_decourt_e_quaresma_com_o_coeficiente_global():
    """Atrito 10·(15/3 + 1) = 60 kPa; ponta 0,3·400·15 = 1800 kPa; ÷ 2, sem os coeficientes parciais 4 e 1,3."""
    c = estaca(metodo=pm.DECOURT)
    assert (c.ponta, c.atrito) == pytest.approx((1800.0 * AREA, 60.0 * PERIMETRO * 10.0))
    assert c.solo == pytest.approx((1800.0 * AREA + 600.0 * PERIMETRO) / 2.0)


def test_escavada_de_grande_diametro_e_erros():
    assert cp.parametros(0.80).tipos[pm.ESC_SECO]["F2"] == 7.0
    assert cp.parametros(0.30).tipos[pm.ESC_SECO]["F2"] == 6.0
    with pytest.raises(ValueError, match="desconhecido"):
        estaca(metodo="outro")
    with pytest.raises(ValueError, match="menor que 1"):
        estaca(fs=0.5)
    with pytest.raises(ValueError, match="catálogo"):
        estaca(catalogo=0.0)
    with pytest.raises(ValueError, match="acima da boca"):
        cp.estaca(furo(), pm.HELICE, 0.40, -1.0, 10.0)


def test_a_menor_carga_governa():
    """Concreto C30 pela classe da norma: 0,85·30000/2,7·A/1,4 = 847,7 kN; solo 635 kN; catálogo de 600 kN."""
    c = estaca()
    assert c.concreto == pytest.approx(0.85 * 30000.0 / 2.7 * AREA / 1.4)
    assert c.governa == "solo" and c.admissivel == c.solo
    k = estaca(catalogo=600.0)
    assert k.governa == "catálogo" and k.admissivel == 600.0


def test_verificacao_da_estaca():
    """Vento: sem majoração por padrão (D-201); com 1,15, só no solo. Tração na capacidade do atrito. Recalque de 15 mm sobre 20 mm."""
    c = estaca()
    assert cp.verificar_estaca(c, c.solo, 0.015) == cp.Verificacao(pytest.approx(1.0), pytest.approx(0.75))
    v = cp.verificar_estaca(c, 1.15 * c.solo, vento=True, fator_vento=1.15)
    assert v.carga == pytest.approx(1.0) and v.atende
    assert not cp.verificar_estaca(c, 1.15 * c.solo, vento=True).atende
    k = estaca(catalogo=600.0)
    assert cp.verificar_estaca(k, 660.0, vento=True, fator_vento=1.15).carga == pytest.approx(1.1)
    assert cp.verificar_estaca(c, -c.tracao).carga == pytest.approx(1.0)
    assert not cp.verificar_estaca(c, 100.0, 0.021).atende


def test_metodo_escolhido_reparte_a_carga_na_mola():
    """Com Aoki e Velloso (F1 = 3, F2 = 3,8), o nó interno passa 71,053·π·0,40 ÷ total da ruptura, por metro."""
    par = cp.parametros(0.40)
    [e] = profundas.estacas_do_grupo(furo(), pm.HELICE, 0.40, 1.0, 10.0, [(0.0, 0.0)], 500.0, par=par)
    c = estaca()
    nos = e.fuste.nos
    # deslocamento de cada nó: do recalque da cabeça para baixo, descontando o encurtamento com a força que resta
    forca, w, passa = 500.0, e.recalque, []
    for a, b in zip(nos, nos[1:]):
        passa.append(a.kz * w)
        forca -= passa[-1]
        w -= forca * (b.z - a.z) / e.fuste.ea
    assert passa[3] == pytest.approx(500.0 * 71.0526 * PERIMETRO / (c.ponta + c.atrito), rel=1e-4)
    assert forca == pytest.approx(500.0 * (c.ponta + 0.5 * c.atrito / 10.0) / (c.ponta + c.atrito), rel=1e-4)


def test_tensao_admissivel_da_base():
    """N = 15: N/5 = 3 kgf/cm² = 294,2 kPa; Teixeira 50 + 150 = 200 kPa; a digitada vale no lugar."""
    assert cp.base(furo(), 2.0, 3.0, 1.0).tensao == pytest.approx(3.0 * 98.0665)
    assert cp.base(furo(), 2.0, 3.0, 1.0, kv_nspt.TEIXEIRA).tensao == pytest.approx(200.0)
    assert cp.base(furo(n=30), 2.0, 3.0, 1.0, kv_nspt.TEIXEIRA).avisos
    assert cp.base(furo(), 2.0, 3.0, 1.0, tensao=250.0).tensao == 250.0
    assert cp.base_do_tubulao(furo(), 2.0, 8.0).tensao == pytest.approx(3.0 * 98.0665)
    with pytest.raises(ValueError, match="desconhecida"):
        cp.base(furo(), 2.0, 3.0, 1.0, "outra")
    with pytest.raises(ValueError, match="maior que zero"):
        cp.base(furo(), 2.0, 3.0, 1.0, tensao=0.0)


def test_equacao_geral_na_argila():
    """Argila, N = 12, φ = 0: Su = 10·12 = 120 kPa, Nc = 5,14; quadrada 2 × 2 m na superfície: sc = 1 + 1/5,14 = 1,19455;
    qult = 120·5,14·1,19455 = 736,9 kPa; ÷ 3 = 245,6 kPa (Df = 0: sem sobrecarga nem fator de profundidade)."""
    r = cp.base(furo(n=12, solo="Argila", nivel_agua=20.0), 2.0, 2.0, 0.0, cp.EQUACAO_GERAL)
    assert r.tensao == pytest.approx(245.6, rel=0.005)


def test_verificacao_da_base():
    c = cp.base(furo(), 2.0, 3.0, 1.0, tensao=200.0)
    assert cp.verificar_base(c, 230.0, vento=True).carga == pytest.approx(1.0)
    assert cp.verificar_base(c, 230.0).carga == pytest.approx(1.15)
    with pytest.raises(ValueError, match="levanta"):
        cp.verificar_base(c, -1.0)
    assert cp.verificar_base(c, 100.0, 0.03, limite=0.025).recalque == pytest.approx(1.2)


def test_criterios_de_fora():
    """`par` do FundaCalc: vale o menor dos três métodos. Na pré-moldada governa Teixeira, e a carga admissível é
    a do próprio método, não a de Aoki e Velloso. A média é recusada."""
    from estructo.fundacoes.estacas import calculadora as ce
    r = ce.calcular(profundas.dados_da_estaca(furo(), pm.PM_CIRCULAR, 0.40, 1.0, 10.0, None), pm.Parametros())
    c = cp.estaca(furo(), pm.PM_CIRCULAR, 0.40, 1.0, 10.0, par=pm.Parametros())
    assert c.metodo == pm.TEIXEIRA and c.solo == pytest.approx(r.padm_geotecnica)
    assert c.solo == pytest.approx((r.teixeira.Rp + r.teixeira.Rl) / 2.0)
    with pytest.raises(ValueError, match="média"):
        cp.estaca(furo(), pm.HELICE, 0.40, 1.0, 10.0, par=pm.Parametros(criterio_final=pm.MEDIA))


def test_limites_da_ponta():
    """Escavada: ponta desprezada, só o atrito 0,03·600·15/6 = 45 kPa. Hélice de 4 m: a ponta de 3000·A = 377 kN passa do atrito,
    71,053·π·0,40·4 = 357,2 kN, e fica nele."""
    c = cp.estaca(furo(), pm.ESC_SECO, 0.40, 1.0, 10.0)
    assert c.ponta == 0.0 and c.solo == pytest.approx(45.0 * PERIMETRO * 10.0 / 2.0)
    h = cp.estaca(furo(), pm.HELICE, 0.40, 1.0, 4.0)
    assert h.ponta == pytest.approx(h.atrito) == pytest.approx(71.0526 * PERIMETRO * 4.0, rel=1e-5)


def test_solo_sem_resistencia_e_avisos():
    c = cp.CapacidadeEstaca(0.0, 0.0, 0.0, 800.0, None, 0.0, pm.AOKI)
    assert cp.verificar_estaca(c, 10.0).carga == math.inf and cp.verificar_estaca(c, -10.0).carga == math.inf
    assert "sondagem termina" in cp.estaca(furo(fim=12), pm.HELICE, 0.40, 1.0, 10.4).avisos[-1]
    assert not any(a.startswith(pm.DECOURT) for a in cp.estaca(furo(fim=11), pm.HELICE, 0.40, 1.0, 10.0).avisos)
    assert "54 %" in cp.estaca(furo(), pm.STRAUSS, 0.32, 1.0, 10.0).avisos[-1]
    assert "bulbo" in cp.base(furo(fim=10), 4.0, 4.0, 9.0).avisos[0]
    rocha = Perfil("R", (CamadaSolo(0.0, 2.0, "Areia"), CamadaSolo(2.0, 9.0, pm.ROCHA_SA)), tuple((float(z), 40.0) for z in range(1, 10)))
    with pytest.raises(ValueError, match="rocha"):
        cp.base(rocha, 2.0, 2.0, 2.0)


def test_memoria_nao_corta_zeros_do_inteiro():
    """N = 20: Teixeira dá 250 kPa, e a memória escreve 250 (não 25)."""
    r = cp.base(furo(n=20, solo="Argila", nivel_agua=20.0), 2.0, 2.0, 0.0, cp.EQUACAO_GERAL)
    assert "= 250 kPa" in r.memoria
