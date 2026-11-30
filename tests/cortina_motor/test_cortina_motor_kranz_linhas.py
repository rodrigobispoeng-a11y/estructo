"""Kranz com várias linhas: linhas incluídas e desconto das forças delas (D-181).

ORÁCULO externo, Caso GEO5-A, etapas 4 a 7 (memorial, páginas 12, 13, 15, 17, 18 e 20; conferidas em 02/11/2026): z_t = H + H0, E_A, δ, forças, lista "Incluído", F, FKmáx e FS por linha.
Regra das incluídas: ajuda do GEO5, "Internal Stability of Anchors": do centro do bulbo mais baixo sai um plano a 45° − φ̄/2 da vertical, φ̄ média acima desse bulbo; conta a linha m quando o bulbo de i, mais alto que o de m, fica fora da área do plano, ou quando o bulbo de m, mais alto que o de i, fica dentro.
Conta à mão do lado da área, com os centros L1 (13,39; 7,37), L2 (12,92; 10,57), L3 (10,34; 14,73): de L2, φ̄ 27,28° pelas camadas, tg(45° − 27,28°/2)·3,20 = 1,95, plano em x = 14,87 na cota de L1, e 13,39 fica do lado da parede: L1 entra em L2, logo dentro é o lado da parede. De L3, φ̄ 27,39°: plano em 12,87 na cota de L2 (L2 em 12,92, fora) e em 14,82 na de L1 (dentro). Dá L1: nenhuma; L2: 1 e 3; L3: 1, como no memorial.

ORÁCULO à mão do polígono com outra linha, α diferente: solo do `test_cortina_kranz_847f` (γ 18, φ' 30°, plano horizontal, G 720, E_A1 48, E_A 30), outra linha a 30° com 100 kN/m.
Vertical: Q·cos 30° + 100·sen 30° = 720, Q = 773,6. Horizontal: F + 100·cos 30° = 773,6·sen 30° − 48 + 30 = 368,8; F = 282,2 kN/m.
"""
import pytest

from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI

CAM = [dict(thickness=1., gamma=19., gamma_sat=None, phi=30., c=0.), dict(thickness=6., gamma=16., gamma_sat=None, phi=27., c=10.), dict(thickness=5., gamma=17.5, gamma_sat=None, phi=27., c=15.),
       dict(thickness=2., gamma=18., gamma_sat=None, phi=28., c=20.), dict(thickness=30., gamma=18., gamma_sat=None, phi=28., c=20.)]
LIN = [dict(z=2.5, alpha=20., s_t=3., L_l=10.5, L_b=7.5), dict(z=5.87, alpha=20., s_t=2., L_l=8.5, L_b=10.5), dict(z=10.97, alpha=20., s_t=2., L_l=6., L_b=10.)]

# etapa, z_t, E_A, δ, forças por linha, {linha: (incluídas, F, FKmáx, FS)}
MEMORIAL = [
    (4, 8.19, 162.55, 13.58, (264.78, 400.), {1: ((), 1019.45, 3058.34, 11.55), 2: ((1,), 1537.48, 3074.97, 7.69)}),
    (5, 14.45, 489.02, 13.67, (259.64, 452.88), {1: ((), 594.42, 1783.27, 6.87), 2: ((1,), 946.03, 1892.07, 4.18)}),
    (6, 14.45, 489.02, 13.67, (259.86, 456.76, 400.), {1: ((), 594.42, 1783.27, 6.86), 2: ((1, 3), 745.96, 1491.92, 3.27), 3: ((1,), 1571.54, 3143.08, 7.86)}),
    (7, 17.70, 733.87, 13.78, (260.01, 457.68, 451.17), {1: ((), 375.08, 1125.23, 4.33), 2: ((1, 3), 396.21, 792.41, 1.73), 3: ((1,), 1023.79, 2047.58, 4.54)}),
]
CASOS = [(e, k, zt, EA, d, Ts, *v) for e, zt, EA, d, Ts, ls in MEMORIAL for k, v in ls.items()]


@pytest.mark.parametrize('e,k,zt,EA,d,Ts,inc,F,FK,FS', CASOS)
def test_memorial_geo5a(e, k, zt, EA, d, Ts, inc, F, FK, FS):
    presentes = [m for m in range(1, len(Ts) + 1) if m != k]
    assert tuple(m for m in presentes if TI.linha_incluida(LIN[k - 1], LIN[m - 1], CAM)) == inc
    outras = [(LIN[m - 1]['alpha'], Ts[m - 1] / LIN[m - 1]['s_t']) for m in inc]
    r = TI.kranz(LIN[k - 1], CAM, 20., zt, EA, d, T=Ts[k - 1], outras=outras)
    assert r['F'] == pytest.approx(F, rel=.005) and r['F_max'] == pytest.approx(FK, rel=.005) and r['FS'] == pytest.approx(FS, rel=.005)


def test_verificacao_desconta_as_linhas_incluidas():
    # etapa 7, linha 2 do memorial, pelo caminho do check: FS 1,73, e não 3,10 da linha isolada
    import math

    from estructo.fundacoes.cortinas.motor import project as P
    from estructo.fundacoes.cortinas.motor import secao as S
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=30., y=0.)], closed=False)
    g = p['segments'][0]
    S.trocar_tipologia(g, 'CORTINA', predimensionar_cortina=False)
    g['soil'].update(q=20., delta=13.78, layers=CAM)
    g['criteria']['method'] = 'Coulomb'
    casos = [dict(fase='7', T=457.68, z_t=17.70, E_A=733.87 * math.cos(math.radians(13.78)), outras=[(1, LIN[0], 260.01), (3, LIN[2], 451.17)])]
    ck = TI.verificar_kranz(g, dict(LIN[1], carater='permanente'), 2, casos)
    assert ck['valor'] == pytest.approx(1.73, rel=.01) and 'linhas 1, 3' in ck['detalhe']
    sem = TI.verificar_kranz(g, dict(LIN[1], carater='permanente'), 2, [dict(casos[0], outras=[])])
    assert sem['valor'] == pytest.approx(3.10, rel=.01) and 'sem desconto' in sem['detalhe']


def test_sem_outras_nao_muda():
    a = TI.kranz(LIN[1], CAM, 20., 14.45, 489.02, 13.67, T=400.)
    b = TI.kranz(LIN[1], CAM, 20., 14.45, 489.02, 13.67, T=400., outras=[])
    assert a == b


def test_poligono_com_outra_linha_a_mao():
    r = TI.kranz(dict(z=4., alpha=0., s_t=1., L_l=8., L_b=4.), [dict(thickness=30., gamma=18., gamma_sat=None, phi=30., c=0.)], 0., 4., 30., 0., T=100., delta1=0., outras=[(30., 100.)])
    assert r['Q'] == pytest.approx(773.6, abs=.5) and r['F'] == pytest.approx(282.2, abs=.5)


def test_outras_acima_da_capacidade_nao_dao_fs_negativo():
    r = TI.kranz(dict(z=4., alpha=0., s_t=1., L_l=8., L_b=4.), [dict(thickness=30., gamma=18., gamma_sat=None, phi=30., c=0.)], 0., 4., 30., 0., T=100., delta1=0., outras=[(0., 1000.)])
    assert r['F'] < 0. and r['FS'] == 0.
