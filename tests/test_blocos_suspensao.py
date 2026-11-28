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


def test_suspensao_pela_espera_da_estaca():
    """D-696 (Eng. Rodrigo, 28/11/2026: «só a espera da estaca»): sem peça nova; o detalhe sai e o aviso dá a área."""
    nec = ar.Necessidades(as_face=1.5, faixas=(ar.Faixa("x", 0.0, 2.0),),
                          suspensoes=(ar.Suspensao("E1", -0.6, 0, 0.4, 1.15),),
                          avisos=("estaca E1 tracionada: a armadura da estaca sobe até o topo do bloco com gancho e leva "
                                  "a suspensão, As ≥ 1.15 cm² (D-696)",))
    arm = ar.armar_bloco(bloco_duas(), nec)
    assert not any("suspens" in p.familia for p in arm.pecas)
    assert any("D-696" in a for a in arm.avisos)


def test_ancoragem_da_espera_com_gancho():
    """Bloco do teste acima (h = 0,8, cabeça no fundo, c = 0,05): disponível 0,75 m. φ16 CA-50, boa aderência, fck 25:
    fbd = 2,25·1,2825 = 2,8856 MPa; ℓb = 16/4·434,78/2,8856 = 602,7 mm; com gancho α = 0,7 → 421,9 mm (≥ 0,3·ℓb, 10φ,
    100 mm)."""
    from estructo.fundacoes.blocos import nos as vn
    res = bt.calcular(bloco_duas(), Carregamento("C", {"P1": Esforcos(N=400, My=300)}, com_peso_proprio=False),
                      beta=1.0, d_linha=0.1)
    sus = [c for c in vn.verificar(res, bloco_duas()).ancoragens if c.barra.startswith("suspensao")]
    assert len(sus) == 1 and sus[0].lb_disp == pytest.approx(0.75)
    assert sus[0].lb_nec == pytest.approx(0.7 * 0.6027, abs=2e-4)
