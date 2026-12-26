"""D-1526 (10/12/2026): viga que PASSA pelo pilar circular com o eixo fora do círculo e a largura dentro dele apoia no
pilar na grelha, com a mola G7 do pilar inteiro (Capo = Lapo = diâmetro).

Oráculo: FOR0004M.GRE do TQS V26 da OBRA-9 (pasta privada), pavimento Superior, P26 Ø 40 com centro em
(8,0081; −4,3926). A V207 (19 × 50) passa em y = −4,6151 (eixo 22,25 cm do centro, fora do círculo) e a V211 em
x = 8,2360 (22,79 cm); o GREFOR.LST avisa «apoio nulo» entre os vãos 1 e 2 das duas, mas o .GRE põe restrição elástica
nos nós 44 (V207, x do centro) e 70 (V211, y do centro) com KRX = KRY = 4034 tf·m, as mesmas do nó 57 do centro (Capo =
Lapo = diâmetro), e KZ = 1,035e5 tf/m (E·A/L do pilar). A viga que TERMINA encostada com o eixo fora do círculo segue
sem apoio (D-1433, Subsolo da mesma obra; `test_mola_g7_s2b2b4.test_eixo_fora_do_pilar_circular_nao_apoia`).

Conta à mão (C30 granito, Ecs = αi·5600·√30, NBR 6118:2023 8.2.8; lance de baixo L = 3,00 m, nenhum acima; LEPMOL = 1,
REDMOL = 4 do `_caso`): viga em X a 0,21 m do centro de um pilar Ø 0,40:
- giro em torno da viga (RX): 4·E·(0,40·0,40³/12)/L/4;
- flexão da viga (RY): 4·E·Leqv·0,40³/12/L/4, Leqv = mín(1,0·bw; 0,40) = 0,20;
- Z: E·π·0,20²/L.
"""
import math

import pytest

from estructo.analitico import cargas
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import elementos as el
from test_grelha_pavimento import _caso, _gerar
from test_mola_g7_s2b2b4 import ECS, _molas

pytestmark = pytest.mark.usefixtures("vigas_sem_trecho_rigido")


def _circular(pontos):
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=())
    cob.lajes.clear()
    cob.vigas.append(el.Viga("VD", b=0.20, h=0.50, pontos=pontos))
    p1 = ed.pilares[0]
    p1.forma = "Circular"
    for lc in p1.lances:
        lc.b = lc.h = 0.40
    return proj, ed, cob, p1


def test_viga_que_passa_com_eixo_fora_do_circulo_apoia_com_a_mola_do_pilar_inteiro():
    proj, ed, cob, p1 = _circular([(-4.0, 0.21), (4.0, 0.21)])
    s = _gerar(proj, ed, cob)
    vs = [v for v in s.vinculos if v.origem[0].elemento_id == p1.id]
    assert len(vs) == 1
    n = s.no(vs[0].no)
    assert (n.x, n.y) == pytest.approx((0.0, 0.21), abs=1e-6)     # projeção do centro no eixo (nó 44 do TQS)
    k = _molas(s, vs[0])
    L = 3.0
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * (0.40 * 0.40 ** 3 / 12) / L / 4, rel=1e-9)
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * 0.20 * 0.40 ** 3 / 12 / L / 4, rel=1e-9)
    assert k[("UZ", "UZ")] == pytest.approx(ECS * math.pi * 0.20 ** 2 / L, rel=1e-6)
    g = cargas.carregar_grelha(proj, ed, s, cob.id)
    assert not any(d.codigo == "S2-MOLA-REGRA" for d in ss.capacidades(g, "PP")[0])


def test_viga_longe_do_pilar_nao_apoia():
    """Eixo a 0,31 m do centro: a largura (0,20) fica fora do círculo (0,31 − 0,10 = 0,21 > 0,20)."""
    proj, ed, cob, p1 = _circular([(-4.0, 0.31), (4.0, 0.31)])
    s = _gerar(proj, ed, cob)
    assert not any(v.origem[0].elemento_id == p1.id for v in s.vinculos)
