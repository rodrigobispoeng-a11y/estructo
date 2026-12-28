"""MET.28q (D-4374): a torção na ponta da viga U não depende do trecho de viga que entra na análise.

Oráculos: a barra comprida de Vlasov com torção constante e a ponta sem empenar (AISC Design Guide 9, seção 2 e apêndice C), com o U pela linha média
(Timoshenko e Gere, Theory of Elastic Stability, tabela A-3), e a mesma ligação com 2 m de viga na malha, sem a barra que continua além do corte."""
import math
from dataclasses import replace
from functools import cache

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

E = 210e6                                                       # kN/m²
S275 = lm.Aco("S275", 275, 410)
UPN200, IPE400 = se.secao_u(0.2, 0.075, 0.0085, 0.0115), se.secao_i(0.400, 0.180, 0.0086, 0.0135, 0.021)
B, H, TF, TW = 0.075 - 0.0085 / 2, 0.2 - 0.0115, 0.0115, 0.0085     # m, a linha média
ATE_O_CENTRO = 3 * B ** 2 * TF / (6 * B * TF + H * TW)              # do meio da alma ao centro de torção, para fora do U
ATE_O_CG = B ** 2 * TF / (2 * B * TF + H * TW)                      # do meio da alma ao centro de gravidade, para dentro
CW = TF * B ** 3 * H ** 2 / 12 * (3 * B * TF + 2 * H * TW) / (6 * B * TF + H * TW)
J = (2 * B * TF ** 3 + H * TW ** 3) / 3
A = math.sqrt(2.6 * CW / J)


@pytest.mark.parametrize("comprimento", [0.3, 0.6])
def test_o_bimomento_na_ponta_presa_e_o_da_barra_comprida(comprimento):
    """10 kN no centro de gravidade: T = 10·(e + xg), e na seção presa |B| = a·T, qualquer que seja o corte. Sem a continuação daria a·T·tanh(L/a)."""
    viga = lt.Barra("V1", UPN200, S275)
    alma = lt.y_da_alma(UPN200)
    pecas = lt.perfil_u(viga, np.zeros(3), comprimento * lt.X)
    no_cg = (alma + ATE_O_CG) * lt.Y
    g = lm.Ligacao(pecas=pecas, casos=["LC1"], elemento=0.02, e=E / 1000, flambagem=0, extremos=[
        lm.Extremo("V1", no_cg, np.diag([-1.0, -1.0, 1.0]), preso=True),
        lm.Extremo("V1", comprimento * lt.X + no_cg, np.eye(3), aplicacao=no_cg, esforcos={"LC1": (0, 0, -10, 0, 0, 0)}, segue=True)])
    r = lm.calcular(g, rigidez=False)
    # ω de mão: na alma, e·z; na mesa, cai de e·h/2 até (e − b)·h/2 na borda, com o sinal da mesa
    x, y, z = r.nos.T
    omega = np.where(abs(abs(z) - H / 2) < 1e-6, np.sign(z) * H / 2 * (ATE_O_CENTRO - (y - alma)), ATE_O_CENTRO * z)
    presa = abs(x) < 1e-6
    bimomento = abs(float((r.casos[0].reacoes[presa, 0] * omega[presa]).sum()))
    esperado = A * 10 * (ATE_O_CENTRO + ATE_O_CG)
    assert bimomento == pytest.approx(esperado, rel=0.05)
    assert esperado * math.tanh(comprimento / A) < 0.9 * esperado


@cache
def _ligada(tipo=lt.TOPO, vz=-10.0, mx=0.0, trecho=0.0, segue=None):
    """(maior tração no parafuso, maior solda), em %, da UPN 200 da D-4370 na alma da IPE 400, ou soldada na mesa de um pilar."""
    viga, casos = lt.Barra("V1", UPN200, S275), {"LC1": (0, 0, vz, mx, 0, 0)}
    if tipo == lt.TOPO:
        p = lt.sugerir(lt.TOPO, viga, lt.Barra("A1", IPE400, S275), apoio=lt.VIGA, desnivel=100.0)
        p = replace(p, aco_chapa=S275, t_chapa=10, solda_mesa=6 / 2 ** 0.5, solda_alma=6 / 2 ** 0.5, fw=427.62, sobra_sup=15, sobra_inf=15, sobra_lat=0,
                    furos=lt.Furacao(16, "8.8", 2, [(k * 30, z) for z in (-55, 55) for k in (-1, 1)]), casos=casos)
    else:
        p = replace(lt.sugerir(lt.SOLDADA, viga, lt.Barra("P1", se.secao_i(0.3, 0.3, 0.011, 0.019), S275)), casos=casos)
    ponta = lt._ponta_da_viga
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(lt, "_ponta_da_viga", lambda p, g, x0, face, minimo=0.0: ponta(p, g, x0, face, max(minimo, trecho)))
        g = lt.montar(p)
    if segue is not None:
        g.extremos = [replace(x, segue=segue and not x.preso) for x in g.extremos]
    g.e, g.flambagem = E / 1000, 0
    r = lm.calcular(g, rigidez=False)
    assert r.casos[0].fator == 1.0
    maior = lambda titulo: max((100 * v.conferencia.aproveitamento for v in r.verificacoes if v.conferencia.titulo.startswith(titulo)), default=0.0)  # noqa: E731
    return maior("Tração no parafuso"), maior("Solda de filete")


def test_a_chapa_de_topo_recebe_o_mesmo_que_com_dois_metros_de_viga():
    """Com 10 kN, em regime elástico. O trecho curto sozinho daria um quinto a menos, contra a segurança."""
    assert _ligada() == pytest.approx(_ligada(trecho=2.0, segue=False), rel=0.08)
    assert _ligada(segue=False)[0] < 0.85 * _ligada(trecho=2.0, segue=False)[0]


def test_a_viga_soldada_recebe_o_mesmo_que_com_dois_metros_de_viga():
    assert _ligada(lt.SOLDADA)[1] == pytest.approx(_ligada(lt.SOLDADA, trecho=2.0, segue=False)[1], rel=0.08)
    assert _ligada(lt.SOLDADA, segue=False)[1] < 0.6 * _ligada(lt.SOLDADA)[1]


def test_o_trecho_nao_muda_a_tracao_nem_a_solda():
    """O caso da comparação com o CYPE, 50 kN, com 0,26 e 0,5 m de viga."""
    assert _ligada(vz=-50.0) == pytest.approx(_ligada(vz=-50.0, trecho=0.5), rel=0.03)


def test_sem_torcao_no_centro_a_viga_que_continua_quase_nao_muda_nada():
    """Mx que anula a excentricidade do centro de gravidade: a carga do empenamento some, e o que sobra é o que a mola segura.
    O centro de torção fica do lado −Y, e a força para baixo em +Y dele gira a viga no sentido de Mx negativo."""
    t = 10 * (ATE_O_CENTRO + UPN200.xg - TW / 2)
    com, sem, torcida = _ligada(mx=t), _ligada(mx=t, segue=False), _ligada()
    assert com == pytest.approx(sem, rel=0.10)
    assert max(com) < max(torcida)


def test_onde_a_viga_continua():
    """Só no U com as mesas presas na ponta e sem travamento. Na chapa simples as mesas empenam livres, e o trecho solto é o mais severo."""
    v, a = lt.Barra("V1", UPN200, S275), lt.Barra("A1", IPE400, S275)
    segue = lambda p: [x.segue for x in lt.montar(replace(p, casos={"LC1": (0, 0, -10, 0, 0, 0)})).extremos if not x.preso]  # noqa: E731
    topo = lt.sugerir(lt.TOPO, v, a, apoio=lt.VIGA, desnivel=100.0)
    assert segue(topo) == [True]
    assert segue(replace(topo, travada=True)) == [False]
    assert segue(lt.sugerir(lt.CHAPA_SIMPLES, v, a, apoio=lt.VIGA)) == [False]
    assert segue(lt.sugerir(lt.TOPO, lt.Barra("V1", se.secao_i(0.3, 0.15, 0.0071, 0.0107), S275), a, apoio=lt.VIGA)) == [False]
