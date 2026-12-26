"""Oráculos independentes pedidos pela auditoria 0.7.19 (TST-01, TST-02, TST-04 e TST-05): verificações que
só tinham teste de fumaça ou tautológico passam a ter a conta à mão ou um valor da literatura."""
from math import pi, sqrt

import pytest

from estructo.fundacoes.sapatas.sapatacalc import design as dz
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.fundacoes.sapatas.sapatacalc.project import example, new_action, validate
from estructo.fundacoes.sapatas.sapatacalc.settlement import CamadaSolo, recalque_sapata


def _isolada(B=2., L=2., h=.55, N=1400., cover=.05):
    p = example()
    p['footing'].update(B=B, L=L, h=h, cover=cover)
    p['cases'] = [dict(id='ELU', nature='De cálculo', self_weight_factor=0., source='teste')]
    p['actions'] = [new_action('P1', 'ELU', N=N)]
    p['soil'].update(limit=0.)
    return validate(p)


# ---------------------------------------------------------------- TST-01


def test_tau_rd1_do_c_linha_pela_conta_a_mao():
    """C′ inteiro na base (4 × 4 m, h = 0,40, N = 1000 kN, C30). τRd1 = 0,13·(1 + √(20/d))·(100·ρ·fck)^(1/3),
    d em cm (19.5.3.2), ρ = √(ρx·ρy) com ρx = As,x/(L·dx) e ρy = As,y/(B·dy) da malha adotada; ρ ≤ 0,02.
    A auditoria conferiu 439,15 kPa com o arranjo da 0.7.18 (Ø 12,5); aqui o arranjo é lido do resultado."""
    r = analyze(_isolada(B=4., L=4., h=.4, N=1000.))['results'][0]
    dsg = r['design']
    a = dsg['armaduras']
    dx, dy = dsg['d_camadas']['x'], dsg['d_camadas']['y']
    rho = sqrt(a['inferior_x']['As']*1e-4/(4*dx) * a['inferior_y']['As']*1e-4/(4*dy))
    pc = next(x for x in dsg['puncao'] if x['contorno'] == 'C′')
    d = pc.get('d', dsg['d'])
    trd1 = .13*min(2., 1+sqrt(20/(d*100)))*(100*min(rho, .02)*30)**(1/3)*1000
    assert pc['tau_rd'] == pytest.approx(trd1, rel=1e-9)
    assert 300 < trd1 < 600                                  # ordem de grandeza da auditoria (439 kPa)


# ---------------------------------------------------------------- TST-02


def test_recalque_medio_da_area_flexivel_no_semiespaco():
    """Quadrado flexível no semiespaço, ν = 0: recalque médio = 0,946·q·B/E (integral da solução de canto,
    quadratura 200 × 200 da auditoria; Is médio = 0,95 em Bowles, 1996, Tab. 5-2). O programa usa uma
    grade 8 × 8 e fica 0,6 % acima (a favor da segurança): tolerância de 1 %."""
    q, B, E = 100., 2., 20.
    r = recalque_sapata(B, B, q, [CamadaSolo(0., 1000., E, 0.)], 0., 400.)
    assert r.medio/1000 == pytest.approx(.9464*q*B/(E*1000), rel=.01)
    assert r.medio/1000 >= .9464*q*B/(E*1000)                # erro do lado da segurança


# ---------------------------------------------------------------- TST-04


def test_as_de_flexao_com_cobrimento_padrao_de_4_cm():
    """Centrada com o cobrimento padrão (4 cm): As da seção S1 pelo bloco retangular, à mão (17.2.2):
    Md = 0,85·fcd·b·0,8x·(d − 0,4x) → x; As = 0,85·fcd·b·0,8x/fyd, com d = h − c − Ø/2 na camada x."""
    p = example('Centrada')
    assert p['footing']['cover'] == pytest.approx(.04)
    r = next(r for r in analyze(p)['results'] if r['nature'] == 'De cálculo')
    dsg = r['design']
    s1 = next(s for s in dsg['secoes'] if s['eixo'] == 'x')
    M, d = s1['M'], s1['d']
    phi = p['materials']['bar_diameter']
    assert dsg['d_camadas']['x'] == pytest.approx(p['footing']['h'] - .04 - phi/2000)
    fcd, fyd = p['materials']['fck']/1.4*1000, 500/1.15*1000
    b = p['footing']['L']                                    # barras em x distribuídas em L
    k = .85*fcd*b*.8
    # k·x·(d − 0,4x) = M → 0,4k·x² − k·d·x + M = 0
    x = (k*d - sqrt((k*d)**2 - 4*.4*k*M))/(2*.4*k)
    As_mao = k*x/fyd
    assert dsg['armaduras']['inferior_x']['calc']*1e-4 == pytest.approx(As_mao, rel=1e-4)


# ---------------------------------------------------------------- TST-05


def test_espacamento_maximo_20_cm_e_2h():
    """20.1: s ≤ 2h e ≤ 20 cm. Com As pequena, o número de barras é o do espaçamento máximo:
    n = ⌈(largura − 2c − Ø)/s_máx⌉ + 1."""
    a = dz.arranjo(1e-6, 3.0, .60, .05, 10.)
    assert a['s_max'] == pytest.approx(.20) and a['s'] <= .20+1e-12
    assert a['n'] == -(-(3.0 - .10 - .01)//.20) + 1
    b = dz.arranjo(1e-6, 3.0, .08, .02, 8.)                 # h = 8 cm: 2h = 16 cm governa
    assert b['s_max'] == pytest.approx(.16) and b['s'] <= .16+1e-12


def test_rho_limitado_a_2_por_cento_no_vrd1():
    """19.4.1: VRd1 = τRd·k·(1,2 + 40ρ1)·bw·d com ρ1 ≤ 0,02 — acima disso não cresce."""
    m = dz.Materiais(30., 500., 1.4, 1.15, 10., 1.)
    v2 = dz.cortante_laje(0., 1., .4, .02, m)
    assert dz.cortante_laje(0., 1., .4, .05, m) == pytest.approx(v2, rel=1e-12)
    tau = .25*.7*.3*30**(2/3)/1.4*1000                      # 0,25·fctd, fctd = 0,7·0,3·fck^(2/3)/γc
    assert v2 == pytest.approx(tau*max(1., 1.6-.4)*(1.2+40*.02)*1.*.4, rel=1e-9)


def test_distorcao_entre_pilares_pela_conta_a_mao():
    """Associada no modelo de placa: β = |w1 − w2|/ℓ com os recalques nos pilares e ℓ a distância entre eles;
    a verificação compara com o limite 1/500."""
    p = example('Associada')
    p['rigid_contact'] = False
    p['cases'] = [c for c in p['cases'] if c['id'] == 'C1']
    p['actions'] = [a for a in p['actions'] if a['case'] == 'C1']
    p['actions'][0]['N'] = 450.                             # cargas diferentes: há distorção
    r = analyze(p)['results'][0]
    ws = r['settlement']['pilares']
    w1, w2 = ws[0], ws[1]
    beta = abs(w1['w'] - w2['w'])/1000/sqrt((w1['x']-w2['x'])**2 + (w1['y']-w2['y'])**2)
    c = next(c for c in r['checks'] if c['verificacao'] == 'Distorção angular entre pilares (ELS)')
    assert c['utilizacao'] == pytest.approx(beta/p['settlement']['distortion_limit'], rel=1e-9)
    assert c['estado'] == ('Atende' if beta <= 1/500 else 'Não atende')


def test_placa_sobre_winkler_westergaard():
    """Placa grande (8 × 8 m, h = 0,30 m, C30) sobre molas uniformes kv = 50 MN/m³ com carga central de
    1000 kN no pilar 40 × 40: deflexão no centro de Westergaard (1926) para carga interna em placa infinita,
    w0 = P/(8·√(k·D)), D = E·h³/(12·(1 − ν²)). A placa finita e a carga distribuída no pilar ficam a
    menos de 10 % do valor da placa infinita com carga pontual."""
    p = example('Centrada')
    p['footing'].update(B=8., L=8., h=.30, depth=1.5)
    p['rigid_contact'] = False
    p['plate'].update(kv_mode='Informado', kv=50000., kv_source='teste')
    p['cases'] = [dict(id='C1', nature='Característica', self_weight_factor=0., source='teste')]
    p['actions'] = [new_action('P1', 'C1', N=1000.)]
    r = analyze(p)['results'][0]
    E = 4760*sqrt(30)*1000*.85                               # Ecs e Eci (NBR 6118, 8.2.8), kPa
    w = max(r['plate']['w'])/1000
    assert w > 0
    for Ec in (E, 4760*sqrt(30)*1000):
        D = Ec*.3**3/(12*(1-.2**2))
        w0 = 1000/(8*sqrt(50000*D))
        if abs(w/w0 - 1) < .10:
            break
    else:
        pytest.fail(f'w = {w*1000:.3f} mm fora de ±10 % de Westergaard ({w0*1000:.3f} mm)')
