"""D-3125 (VI.11h6): a reação de um apoio é a força que ele faz na viga. A carga concentrada que a laje entrega à viga dentro do pilar
é ação e não entra na soma dos saltos do cortante. Na OBRA-8 (Modelo IV, V514 no P21) o pórtico do Estructo e o do TQS V26 dão a mesma força
na ponta, e a leitura mostrava 20 contra −133 kN. Oráculos à mão abaixo, com números inventados."""
import pytest

from estructo.analitico import combinacoes as cm
from estructo.tqs import comparar_vigas as cv
from estructo.vigas import leitura as lt
from estructo.vigas.esforcos import ELU, SOLVER, DiagramaViga, EsforcoViga, reacao_dentro_do_apoio

# Viga de 6,00 m sob q = 10 kN/m apoiada nas pontas (30 kN em cada apoio), com P = 60 kN para cima a 0,01 m do apoio da esquerda:
# R_esq = 30 − 60·(5,99/6) = −29,9 kN; V salta de −29,9 − 0,1 = −30,0 para +30,0 em x = 0,01. R_dir = 30 − 60·0,01/6 = 29,9 kN.
XS = (0.0, 0.01, 0.01, 0.10, 3.0, 5.90, 6.0)
VS = (-29.9, -30.0, 30.0, 29.1, 0.1, -28.9, -29.9)


def test_a_carga_dentro_do_apoio_nao_entra_na_reacao():
    assert reacao_dentro_do_apoio(XS, VS, -0.10, 0.10, cargas=(1,)) == pytest.approx(-29.9)
    assert reacao_dentro_do_apoio(XS, VS, 5.90, 6.10, cargas=(1,)) == pytest.approx(29.9)


def test_sem_marca_de_carga_a_leitura_e_a_de_antes():
    """Dois saltos sem marca podem ser dois nós do pilar (D-1227): somam-se, −29,9 + 60,0 = 30,1."""
    assert reacao_dentro_do_apoio(XS, VS, -0.10, 0.10) == pytest.approx(30.1)


def test_cortante_da_ponta_do_vao_le_antes_da_carga():
    e = EsforcoViga("v", SOLVER, (DiagramaViga("ELU1", ELU, (0.0, 0.0, 0.0, 3.0, 6.0), (0.0,) * 5, (-29.9, -30.0, 30.0, 0.1, -29.9),
                                               cargas=(1,)),))
    assert cv._cortantes_na_ponta(e, 0.0, True) == pytest.approx([-29.9])
    assert cv._cortantes_na_ponta(e, 6.0, False) == []           # sem carga na ponta: a leitura normal


def test_a_leitura_do_solver_marca_so_as_cargas_da_barra():
    """Duas barras de 3 m em linha com uma carga na primeira: a marca fica no par de estações da carga, não na emenda (o apoio)."""
    est = [cm.Estacao("a", 0.0, "esq"), cm.Estacao("a", 1.0, "esq"), cm.Estacao("a", 1.0, "dir"), cm.Estacao("a", 3.0, "dir")]
    b1, b2 = object(), object()
    pontos = [(e.x, b1, e) for e in est] + [(3.0, b2, cm.Estacao("b", 0.0, "esq")), (6.0, b2, cm.Estacao("b", 3.0, "dir"))]
    assert lt.saltos_de_carga(pontos) == (1,)
