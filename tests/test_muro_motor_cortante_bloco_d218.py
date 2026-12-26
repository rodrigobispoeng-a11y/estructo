# P.6c10 (17/11/2026): vindo do MuroCalc (`tests/test_cortante_bloco_d218.py`, commit c4b71cf, inalterado até c02aea7) com o motor das estacas
# e do bloco; só os imports trocados para `estructo.fundacoes.muros.motor` e fora os testes do detalhamento, da memória,
# do quantitativo e do DXF do app (módulos que não vieram). Oráculos intactos.
"""D-218 (pedido do Eng. Rodrigo em 05/11/2026: "a armadura da base com estacas gera vários estribos"): cortante da viga
longitudinal sobre a linha de estacas pelo apoio direto da NBR 6118:2026, 17.4.1.2.1 a — a parcela da carga distribuída é
constante entre a estaca e a seção a d/2 da face dela; a biela (VRd2) com o cortante na face.

Oráculo à mão (cortante_calculo): V_eixo = 0,625·q·s; V_face = V_eixo − q·Ø/2; V_calc = V_eixo − q·(Ø/2 + d/2).
  q = 135,347 kN/m, s = 2,00 m → V_eixo = 0,625·135,347·2 = 169,184 kN; Ø = 0,30 m, d = 0,33 m:
  V_face = 169,184 − 135,347·0,15 = 148,882 kN; V_calc = 169,184 − 135,347·(0,15 + 0,165) = 126,549 kN.
Caso da tela (T1 do projeto inicial sobre estacas Ø30 a 2,00 m, base de 40 cm): VRd1 = 152,35 kN na linha da frente → antes
VSd = 169,18 > VRd1 e o automático punha estribo de 10 ramos; agora 126,55 ≤ 152,35, sem estribo calculado (2 ramos construtivos).
"""
import pytest

from estructo.fundacoes.muros.motor import armadura_auto_muro as AM
from estructo.fundacoes.muros.motor import bloco_estacas as BE
from estructo.fundacoes.muros.motor import dimensionamento as D
from estructo.fundacoes.muros.motor import trecho as P


def test_oraculo_cortante_no_apoio_direto():
    V = .625 * 135.347 * 2.
    assert V == pytest.approx(169.184, abs=1e-3)
    Vc, Vf = BE.cortante_calculo(V, 135.347, .30, .33)
    assert Vc == pytest.approx(126.549, abs=1e-3)
    assert Vf == pytest.approx(148.882, abs=1e-3)
    assert BE.cortante_calculo(10., 100., .3, .3) == (0., 0.)          # nunca negativo


def test_sem_a_reducao_o_de_antes(monkeypatch):
    monkeypatch.setattr(BE, 'CORTANTE_D2', False)
    assert BE.cortante_calculo(169.184, 135.347, .30, .33) == (169.184, 169.184)


def _t1_estacas():
    p = P.projeto_inicial()
    s = p['segments'][0]
    s['foundation'] = dict(type='piles', piles=dict(kind='Hélice contínua', diameter=.30, spacing=2.0, spacing_front=None,
                                                    spacing_back=None, x_front=.25, x_back=1.25, informar='B', length=4.0,
                                                    compression=None, tension=None, horizontal=None))
    s['armadura_auto'] = {k: True for k in s['armadura_auto']}
    return P.validate(p)


