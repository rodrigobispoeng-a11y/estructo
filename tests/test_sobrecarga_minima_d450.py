"""D-450 (decisão do Eng. Rodrigo, 21/11/2026): sobrecarga no aterro do muro com 20 kPa de padrão e aviso abaixo.

Oráculo (conta à mão): 20 kPa = 20 kN/m² ÷ 9,80665 kN/tf = 2,039 tf/m² ≈ 2,04 tf/m²; 10 kPa ≈ 1,02 tf/m².
"""
from estructo import criterios as cr
from estructo.modelo import AVISO
from estructo.modelo import muros as mu
from estructo.modelo.empuxo import Empuxo, SOBRECARGA_PADRAO, sobrecarga_minima
from estructo.unidades import KN_POR_TF


class _Ed:
    id, norma = "e1", "NBR 6118:2023"

    def __init__(self, q):
        self.empuxo = Empuxo(sobrecarga=q)


class _Muro:
    id, nome = "m1", "MU1"

    def __init__(self, q=None):
        self.sobrecarga = q


def test_padrao_e_criterio_20_kpa():
    assert SOBRECARGA_PADRAO == 20.0 and Empuxo().sobrecarga == 20.0
    assert sobrecarga_minima() == 20.0 and cr.POR_CHAVE["muros_sobrecarga_minima"].grandeza == "pressao"
    assert round(20.0 / KN_POR_TF, 2) == 2.04


def test_aviso_abaixo_do_minimo_herdado_do_edificio():
    p = mu.aviso_sobrecarga_do_muro(_Ed(10.0), _Muro(), "edificios[0].pavimentos[0].muros[0]")
    assert len(p) == 1 and p[0].severidade == AVISO
    assert p[0].caminho == "edificios[0].empuxo.sobrecarga"
    assert "1,02 tf/m²" in p[0].mensagem and "2,04 tf/m²" in p[0].mensagem


def test_sem_aviso_no_minimo_e_acima():
    assert mu.aviso_sobrecarga_do_muro(_Ed(20.0), _Muro(), "b") == []
    assert mu.aviso_sobrecarga_do_muro(_Ed(10.0), _Muro(25.0), "b") == []   # a sobreposição do muro vale


def test_aviso_na_sobreposicao_do_muro():
    p = mu.aviso_sobrecarga_do_muro(_Ed(20.0), _Muro(5.0), "edificios[0].pavimentos[0].muros[0]")
    assert len(p) == 1 and p[0].caminho == "edificios[0].pavimentos[0].muros[0].sobrecarga"
