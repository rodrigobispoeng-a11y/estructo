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

D-4083 (26/12/2026): a conta acima é a hipótese de 10/12 e fica no teste com `grelha_pilar_circular_poligono` = 0. Ela não dá os números do
TQS: KRX/KZ = 4034/1,035e5 = 0,03898 m², e 4·(0,40⁴/12)/(π·0,20²) = 0,0679. Com o polígono de 16 lados, A = 8·R²·sen 22,5° = 0,12246 m² e
I = 1,1935e-3 m⁴ (conta na D-3912), 4·I/A = 0,03899; no .GRE do TQS V25 (nós 49 e 73, L = 3,63 m, 1,1·Ecs = 2,952e6 tf/m²),
4·E·I/L = 3883 tf·m e E·A/L = 9,959e4 tf/m, iguais aos impressos.
"""
import math

import pytest

from estructo.analitico import cargas
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from test_grelha_pavimento import _caso, _gerar
from test_mola_g7_s2b2b4 import ECS, _molas

pytestmark = pytest.mark.usefixtures("vigas_sem_trecho_rigido")


def _circular(pontos, poligono=1.0):
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=())
    cob.lajes.clear()
    cob.vigas.append(el.Viga("VD", b=0.20, h=0.50, pontos=pontos))
    p1 = ed.pilares[0]
    p1.forma = "Circular"
    for lc in p1.lances:
        lc.b = lc.h = 0.40
    proj.criterios.append(Criterio("grelha_pilar_circular_poligono", poligono, "edifício", ed.id))
    return proj, ed, cob, p1


def test_viga_que_passa_com_eixo_fora_do_circulo_apoia_com_a_mola_do_pilar_inteiro():
    proj, ed, cob, p1 = _circular([(-4.0, 0.21), (4.0, 0.21)], 0.0)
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


def test_molas_do_poligono_de_16_lados_com_o_eixo_fora_do_circulo():
    """D-4083: giros iguais nas duas direções, pela inércia do polígono, e Z pela área dele, na proporção do .GRE do TQS."""
    proj, ed, cob, p1 = _circular([(-4.0, 0.21), (4.0, 0.21)])
    s = _gerar(proj, ed, cob)
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == p1.id]
    k = _molas(s, v)
    area = 8 * 0.20 ** 2 * math.sin(math.pi / 8)
    inercia = 16 / 24 * 0.20 ** 4 * math.sin(math.pi / 8) * (2 + math.cos(math.pi / 8))
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * inercia / 3.0 / 4, rel=1e-6)
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * inercia / 3.0 / 4, rel=1e-6)
    assert k[("UZ", "UZ")] == pytest.approx(ECS * area / 3.0, rel=1e-6)
    assert 4 * k[("RX", "RX")] / k[("UZ", "UZ")] == pytest.approx(3883 / 9.959e4, rel=1e-3)
    assert 4 * k[("RX", "RX")] / k[("UZ", "UZ")] == pytest.approx(4034 / 1.035e5, rel=1e-3)
    assert (2.952e6 * 4 * inercia / 3.63, 2.952e6 * area / 3.63) == pytest.approx((3883, 9.959e4), rel=1e-3)


def test_viga_que_corta_o_circulo_com_a_corda_do_poligono():
    """D-4083: P26 no Térreo da OBRA-9 (FOR0004M.GRE, nós 118 e 137): a viga a 0,1482 m do centro tem 1,558e4 tf·m em torno dela e 6719 tf·m
    na flexão, contra 1,328e4 da inércia do polígono (nó 118, eixo fora): razões 1,173 e 0,506. À mão, Capo = 0,2629, Lapo = 0,40 e
    Leqv = 0,20 (LEPMOL 1): Capo·Lapo³/12/I = 1,1747 e Leqv·Capo³/12/I = 0,2538 (a metade de 0,506, que tem Leqv = Lapo)."""
    inercia = 16 / 24 * 0.20 ** 4 * math.sin(math.pi / 8) * (2 + math.cos(math.pi / 8))
    proj, ed, cob, p1 = _circular([(-4.0, 0.1482), (4.0, 0.1482)])
    s = _gerar(proj, ed, cob)
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == p1.id]
    k, base = _molas(s, v), 4 * ECS * inercia / 3.0 / 4
    capo = 2 * (0.14142 - 0.06488 * (0.1482 - 0.14142) / 0.04336)
    assert k[("RX", "RX")] / base == pytest.approx(capo * 0.40 ** 3 / 12 / inercia, rel=2e-4)
    assert k[("RY", "RY")] / base == pytest.approx(0.20 * capo ** 3 / 12 / inercia, rel=2e-4)
    assert k[("RX", "RX")] / base == pytest.approx(1.558 / 1.328, rel=2e-3)
    assert 2 * k[("RY", "RY")] / base == pytest.approx(6719 / 13280, rel=5e-3)


def test_viga_longe_do_pilar_nao_apoia():
    """Eixo a 0,31 m do centro: a largura (0,20) fica fora do círculo (0,31 − 0,10 = 0,21 > 0,20)."""
    proj, ed, cob, p1 = _circular([(-4.0, 0.31), (4.0, 0.31)])
    s = _gerar(proj, ed, cob)
    assert not any(v.origem[0].elemento_id == p1.id for v in s.vinculos)
