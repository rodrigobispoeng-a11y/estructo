"""VN.9a: a força do vento por parafuso da telha num caso avulso (D-4093), com as contas à mão."""
import pytest

from estructo.aco import parafuso_telha as pt
from estructo.modelo import produtos_fechamento as pr


def _telha(nome="Trapezoidal 40/980", espessura="0,50 mm", **outros):
    p = pr.PRODUTOS[nome]
    return pt.TelhaAvulsa(p, p.variante(espessura), **outros)


@pytest.mark.parametrize("vaos, coef", [(1, 0.5), (2, 10 / 8), (3, 11 / 10), (4, 8 / 7)])
def test_reacao_em_vaos_iguais(vaos, coef):
    """Coeficientes da viga contínua com carga em todos os vãos (tabelas de resistência dos materiais): 1/2, 10/8, 11/10 e 32/28."""
    assert pt.reacao_avulsa(1.8, vaos) == pytest.approx(coef * 1.8)


def test_reacao_com_balanco():
    """Um vão de 2 m e balanço de 0,8 m: momentos no primeiro apoio, R2 = 2,8² / 2 / 2 = 1,96 m."""
    assert pt.reacao_avulsa(2.0, 1, 0.8) == pytest.approx(1.96)
    # dois vãos de 2 m e balanço de 1 m: M3 = −0,5; 8·M2 = −4 + 1 → M2 = −0,375; R3 = 1 + 1 + (0,5 − 0,375)/2 = 2,0625; R2 = 2 + 0,375/2 − 0,125/2 = 2,125
    assert pt.reacao_avulsa(2.0, 2, 1.0) == pytest.approx(2.125)


def test_forca_e_aproveitamento_a_mao():
    """Sucção de 1,00 kN/m², terças a 1,80 m, dois vãos, quatro parafusos na telha de 980 mm com 5 ondas de 196 mm (o pior leva 1,5 onda):
    1,4 · 1,00 · 1,25 · 1,80 · 0,294 = 0,9261 kN. Rasgamento: t = 0,46 mm, dw = 7,94 + 2,54 + 0,46 = 10,94 mm, 1,5 · 0,46 · 10,94 · 310 / 2000 = 1,1700 kN."""
    r = pt.verificar(_telha(), 1.0, 1.8)
    assert r.forca == pytest.approx(0.9261, rel=1e-4)
    assert r.aproveitamento == pytest.approx(0.9261 / 1.1700, rel=1e-3) and r.bastam == 4


def test_quantos_bastam():
    """Com 1,50 kN/m²: 1,389 kN com quatro parafusos e 0,926 kN com um em cada onda; com 2,00 kN/m² nem assim (1,235 kN)."""
    assert pt.verificar(_telha(), 1.5, 1.8).bastam == 5
    assert pt.verificar(_telha(), 2.0, 1.8).bastam is None


def test_pressao_contra_o_apoio_nao_puxa():
    r = pt.verificar(_telha(), -1.0, 1.8)
    assert r.forca == 0.0 and r.aproveitamento == 0.0 and r.bastam == 4


def test_a_mesa_fina_governa_pelo_arrancamento():
    """0,85 · 1,2 mm · 5,5 mm · 400 MPa / 2 = 1,122 kN, menos que os 1,170 kN da telha."""
    rs, falta = pt.resistencias_da(_telha(tf=0.0012))
    assert rs[0].nome == pt.ARRANCA and rs[0].rd == pytest.approx(1.122)
    assert falta == ["a tração do próprio parafuso, do catálogo dele"]


def test_termoacustica_pede_o_ensaio():
    t = _telha("Isotelha trapezoidal 1000", "PIR 30 mm", tracao=12.36)
    rs, falta = pt.resistencias_da(t)
    assert pt.RASGA not in [r.nome for r in rs] and len(falta) == 1 and "termoacústica" in falta[0]
    rs, falta = pt.resistencias_da(_telha("Isotelha trapezoidal 1000", "PIR 30 mm", tracao=12.36, ensaio=2.4))
    assert rs[0] == pt.Resistencia(pt.RASGA, 1.2, "ensaio") and not falta


@pytest.mark.parametrize("ruim", [{"tf": 0.0}, {"fu": 0.0}, {"vaos": 0}, {"parafusos": 1}, {"balanco": -0.1}])
def test_dados_impossiveis(ruim):
    with pytest.raises(ValueError):
        pt.verificar(_telha(**ruim), 1.0, 1.8)


def test_conselho():
    assert pt.conselho(5, pt.RASGA) == "passe para 5 parafusos por telha"
    assert "telha mais grossa" in pt.conselho(None, pt.RASGA) and "mesa mais grossa" in pt.conselho(None, pt.ARRANCA) and "mais resistente" in pt.conselho(None, pt.ROMPE)
