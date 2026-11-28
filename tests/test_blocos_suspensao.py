"""Q.9c3 (D-696): suspensão da estaca tracionada e arranque tracionado com as barras do pilar. Oráculo à mão."""
from types import SimpleNamespace as NS

import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.reacoes import ForaDoDominio


def bloco_duas():
    est = (Estaca("E1", -0.6, 0, 0.4), Estaca("E2", 0.6, 0, 0.4))
    return Bloco("B", ((-1, -0.4), (1, -0.4), (1, 0.4), (-1, 0.4)), 0.8, est,
                 (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),))


@pytest.mark.parametrize("solucao", ["elástica", "mínimo aço"])
def test_suspensao_da_estaca_tracionada(solucao):
    """N = 400, My = 300 sobre estacas a ±0,6: R = 200 ± 300·0,6/(2·0,6²) = 200 ± 250 → E1 = −50 kN (tração). A única
    barra vertical no nó da estaca tracionada é a suspensão (nenhuma biela chega a ela, Q.5d): T = 50 kN,
    As = 50/43,478 = 1,150 cm²; E2 comprimida, sem suspensão."""
    res = bt.calcular(bloco_duas(), Carregamento("C", {"P1": Esforcos(N=400, My=300)}, com_peso_proprio=False),
                      solucao=solucao, beta=1.0, d_linha=0.1)
    s = ar.suspensoes_da_trelica(res, bloco_duas())
    assert set(s) == {"E1"} and s["E1"] == pytest.approx(50 / (500 / 1.15 / 10), rel=1e-4)


def _res(tipo_no, bitola):
    """Envoltória mínima com um arranque tracionado: nó do pilar com ou sem a barra dimensionada."""
    pele = NS(as_face=0.0)
    comp = NS(as_dist_x=0.0, as_dist_y=0.0, pele=pele, suspensao_exigida=False)
    a = NS(xyz=(0.0, 0.0, 0.7), tipo=tipo_no, dono="P1", bitola=bitola)
    b_ = NS(xyz=(0.0, 0.0, 0.1), tipo="arranque", dono="P1", bitola=bitola)
    arr = NS(barra=NS(tipo="arranque", i=0, j=1), forca=50.0, as_nec=1e-4)
    tre = NS(modelo=NS(nos=(a, b_)), barras=(arr,))
    return NS(erro_reacoes=None, combinacoes=(NS(combinacao="U1", erro=None, trelica=tre, complementares=comp,
                                                  fendilhamento=()),))


def test_arranque_tracionado_com_a_barra_do_pilar_passa():
    """Com a barra do pilar (Q.5d3) o arranque tracionado é a própria armadura do pilar: nada a recusar."""
    ar.necessidades(_res("pilar", 16.0))
    with pytest.raises(ForaDoDominio, match="sem a armadura do pilar"):
        ar.necessidades(_res("pilar", 0.0))


def test_suspensao_ainda_recusada_no_detalhe():
    nec = ar.Necessidades(suspensoes=(ar.Suspensao("E1", -0.6, 0, 0.4, 1.15),))
    with pytest.raises(ForaDoDominio, match="E1 tracionada"):
        ar.armar_bloco(bloco_duas(), nec)
