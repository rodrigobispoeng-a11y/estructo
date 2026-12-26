"""Bielas e tirantes, pressão de contato, ancoragem, arranque, pilares girados/poligonais, punção
conjunta e capacidade de carga integrada, contra contas manuais independentes."""
from math import sqrt, pi, tan, radians, sin, cos
import pytest
from estructo.fundacoes.sapatas.sapatacalc.project import example as _example, new_column, new_action, validate
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.fundacoes.sapatas.sapatacalc import design as dz, structure as st


def example(kind='Centrada'):
    # valores conferidos à mão com c = 5 cm (o padrão do programa passou a 4 cm)
    p = _example(kind)
    p['footing']['cover'] = .05
    return p


FCD = 30/1.4*1000            # kPa
FYD = 500/1.15*1000
FCTD = .7*.3*30**(2/3)/1.4   # MPa
FBD = 2.25*FCTD              # boa aderência, Ø < 32


def isolada(B=2., L=2., h=.55, N=1400., bx=.4, by=.4, cases=('De cálculo',)):
    p = example()
    p['footing'].update(B=B, L=L, h=h)
    p['columns'][0].update(width=bx, depth=by)
    p['cases'] = [dict(id=f'C{i}', nature=n, self_weight_factor=0., source='teste') for i, n in enumerate(cases)]
    p['actions'] = [new_action('P1', f'C{i}', N=N) for i in range(len(cases))]
    p['soil'].update(limit=0.)
    return validate(p)


def checks(r):
    return {c['verificacao']: c for c in r['checks']}


def test_lebelle_tie_and_nodes_centered():
    # T = P(A − ap)/(8d); tg θ = d/((A − ap)/4); σ = P/(ap·bp·sen²θ)
    r = analyze(isolada())['results'][0]
    d = .55-.05-.0125
    b = r['design']['bielas'][0]
    T = 1400*(2-.4)/(8*d)
    for t in b['tirantes']:
        assert t['T'] == pytest.approx(T, rel=1e-9)
        assert t['tg'] == pytest.approx(d/.4, rel=1e-9)
    tg = d/.4
    assert b['sigma_sup'] == pytest.approx(1400/(.16*tg**2/(1+tg**2)), rel=1e-9)
    assert b['fcd1'] == pytest.approx(.85*(1-30/250)*FCD, rel=1e-12)
    assert b['fcd2'] == pytest.approx(.60*(1-30/250)*FCD, rel=1e-12)
    c = checks(r)['Bielas e tirantes']
    As = r['design']['armaduras']['inferior_x']['As']*1e-4
    assert c['estado'] == ('Atende' if T <= As*FYD else 'Não atende')


def test_no_superior_confinado_pela_pressao_de_contato():
    # pilar 25 × 25, sapata rígida: σ sem confinamento passa de fcd1, mas o nó sob o pilar é verificado na
    # pressão de contato (21.2.1, até 3,3·fcd·Ac0 = 4420 kN ≥ 2600 kN)
    r = analyze(isolada(h=.75, N=2600., bx=.25, by=.25))['results'][0]
    b = r['design']['bielas'][0]
    assert b['sigma_sup'] > b['fcd1']
    ck = checks(r)
    assert ck['Pressão de contato do pilar']['estado'] == 'Atende'
    assert 'nó superior σ' not in ck['Bielas e tirantes']['detalhe']
    assert ck['Bielas e tirantes']['estado'] == 'Atende', ck['Bielas e tirantes']['detalhe']


def test_steep_strut_uses_d_over_2():
    # balanço curto e sapata alta: tg θ > 2 → braço d/2 e T = F·(d/2)/d = F/2
    r = analyze(isolada(B=1.2, L=1.2, h=.8, N=800.))['results'][0]
    t = r['design']['bielas'][0]['tirantes'][0]
    assert t['tg'] > 2 and t['limitado']
    assert t['T'] == pytest.approx(400/2, rel=1e-9)


def test_flexible_footing_struts_not_applicable():
    r = analyze(isolada(B=4., L=4., h=.4, N=1000.))['results'][0]
    assert checks(r)['Bielas e tirantes']['estado'] == 'Não aplicável'


def test_combined_transverse_tie():
    # faixa transversal, carga centrada: F = N/2 em Bt/4, nó em bp/4 → T = (N/2)(Bt − bp)/(4d)
    p = example('Associada')
    p['footing']['h'] = .7          # faixa rígida: h ≥ (2 − 0,4)/3
    r = analyze(p)['results'][1]
    d = .7-.05-.0125
    b = r['design']['bielas'][0]
    T = 420/2*(2-.4)/(4*d)
    assert max(t['T'] for t in b['tirantes']) == pytest.approx(T, rel=1e-9)
    assert {t['eixo'] for t in b['tirantes']} == {'y'}


def test_contact_pressure_and_bursting():
    # Ac1 homotético inscrito na base (21.2.1; sem limite pela altura, que é do EC2): k = 2/0,4 = 5,
    # √(Ac1/Ac0) = 5 > 3,3 → FRd = 3,3·fcd·Ac0
    r = analyze(isolada())['results'][0]
    c = r['design']['contato'][0]
    assert c['a1'] == pytest.approx(2., rel=1e-12)
    assert c['FRd'] == pytest.approx(3.3*.16*FCD, rel=1e-12)
    # fretagem com o espraiamento limitado à altura (0.7.20, EST-06): a1 = mín(2,0; 0,4 + 0,55) = 0,95 m
    assert c['a1_fret'] == pytest.approx(.95, rel=1e-12)
    assert c['Rst_x'] == pytest.approx(.25*1400*(1-.4/.95), rel=1e-12)
    assert c['As_fret_x'] == pytest.approx(.25*1400*(1-.4/.95)/FYD, rel=1e-12)


def test_contact_pressure_near_edge():
    # pilar a 0,4 m da borda: k = 2·0,4/0,4 = 2 → FRd = Ac0·fcd·√4
    p = isolada(B=2., L=2.)
    p['columns'][0]['x'] = .6
    r = analyze(p)['results'][0]
    c = r['design']['contato'][0]
    assert c['Ac1'] == pytest.approx(4*.16, rel=1e-12)
    assert c['FRd'] == pytest.approx(.16*FCD*2, rel=1e-12)


def test_flexure_anchorage_hand_calculation():
    # c = 0,8 > h = 0,55: disponível (c − h − c_nom) + (h − 2c_nom); ℓb = Ø/4·fyd/fbd ≥ 25Ø
    r = analyze(isolada())['results'][0]
    a = next(x for x in r['design']['ancoragem'] if x['eixo'] == 'x')
    lb = max(.0125/4*500/1.15/FBD, 25*.0125)
    arm = r['design']['armaduras']['inferior_x']
    nec = max(lb*arm['req']/arm['As'], .3*lb, .125, .10)
    assert a['lb'] == pytest.approx(lb, rel=1e-9)
    assert a['lb_nec'] == pytest.approx(nec, rel=1e-9)
    assert a['disponivel'] == pytest.approx(.8-.55-.05+.55-.1, rel=1e-12)
    assert checks(r)['Ancoragem das armaduras']['estado'] == 'Atende'


def test_short_overhang_anchorage_uses_vertical_leg():
    r = analyze(isolada(B=1.2, L=1.2, h=.8, N=800.))['results'][0]
    a = r['design']['ancoragem'][0]
    # 0.7.26: com c ≤ h mede-se da face do pilar: (c − cobrimento) + perna
    assert a['c'] == pytest.approx(.4) and a['disponivel'] == pytest.approx((.4-.05)+(.8-.1))
    assert a['reto'] == pytest.approx(.35) and a['perna'] == pytest.approx(.7)


@pytest.mark.parametrize('phi, estado', [(16., 'Não atende'), (10., 'Atende')])
def test_starter_bars(phi, estado):
    # ℓb = Ø/4·fyd/fbd: Ø16 → 53,4 cm > d = 48,75 cm; Ø10 → 33,4 cm
    p = isolada(); p['materials']['column_bar_diameter'] = phi
    r = analyze(p)['results'][0]
    a = r['design']['arranque'][0]
    assert a['lb'] == pytest.approx(max(phi/4000*500/1.15/FBD, 25*phi/1000), rel=1e-9)
    assert checks(r)['Arranque dos pilares']['estado'] == estado


def test_starter_unknown_is_unverified():
    p = isolada(); p['materials']['column_bar_diameter'] = None
    assert checks(analyze(p)['results'][0])['Arranque dos pilares']['estado'] == 'Não verificado'


def test_large_bars_need_splitting_check():
    p = isolada(); p['materials']['bar_diameter'] = 25.
    assert checks(analyze(p)['results'][0])['Fendilhamento (Ø ≥ 25 mm)']['estado'] == 'Não verificado'


# ---------------------------------------------------------------- pilares girados e poligonais


def test_rotated_rectangle_equivalent():
    col = dict(new_column(), width=.3, depth=.6, angle=30.)
    p = dz.pilar_de(col)
    wx = .3*cos(radians(30))+.6*sin(radians(30))
    wy = .3*sin(radians(30))+.6*cos(radians(30))
    assert p.bx*p.by == pytest.approx(.18, rel=1e-12)
    assert p.bx/p.by == pytest.approx(wx/wy, rel=1e-12)
    assert (p.x, p.y) == pytest.approx((0., 0.), abs=1e-12)


def test_circular_equivalent():
    col = dict(new_column(), shape='Circular', diameter=.5)
    p = dz.pilar_de(col)
    assert p.bx == pytest.approx(sqrt(pi*.25/4), rel=1e-12) and p.by == pytest.approx(p.bx)
    assert p.area == pytest.approx(pi*.25/4, rel=1e-12)


def test_polygon_centroid_and_load_transport():
    # L: 0,6 × 0,2 (base) + 0,2 × 0,4 (alma); centroide por decomposição
    col = dict(new_column(), shape='Poligonal', x=.1, y=0.,
               vertices=[[0, 0], [.6, 0], [.6, .2], [.2, .2], [.2, .6], [0, .6]])
    p = dz.pilar_de(col)
    A1, A2 = .12, .08
    xc = .1+(A1*.3+A2*.1)/(A1+A2)
    yc = (A1*.1+A2*.4)/(A1+A2)
    assert p.area == pytest.approx(.2, rel=1e-12)
    assert (p.x, p.y) == pytest.approx((xc, yc), rel=1e-12)
    assert len(p.contorno) == 5           # envoltória convexa do L
    proj = example(); proj['columns'] = [col]
    proj['actions'][0].update(N=500., Mx=10., My=20., z=proj['footing']['h'])
    c = st.cargas_no_topo(proj, 'C1', [p])[0]
    assert c.My == pytest.approx(20+(.1-xc)*500, rel=1e-12)
    assert c.Mx == pytest.approx(10-(0-yc)*500, rel=1e-12)


def test_polygon_column_full_analysis_runs_in_both_models():
    p = example()
    p['columns'][0].update(shape='Poligonal', vertices=[[-.3, -.2], [.3, -.2], [.1, .25], [-.25, .2]], angle=15.)
    for rigido in (True, False):
        p['rigid_contact'] = rigido
        for r in analyze(p)['results']:
            assert r['error'] is None
            if r['nature'] == 'De cálculo':
                assert checks(r)['Pilares girados ou poligonais']['estado'] == 'Atende'
                assert checks(r)['Punção: contorno C']['estado'] in ('Atende', 'Não atende')


# ---------------------------------------------------------------- punção conjunta


def test_group_punching_contour():
    # dois pilares 0,3 × 0,3 com 0,4 m entre faces (< 2d): C′ conjunto = retângulo 1,0 × 0,3
    # afastado 2d; u = 2(1,0 + 0,3) + 2π·2d; redução = q·(área do contorno arredondado)
    p = example()
    p['footing'].update(B=5., L=4., h=.4)
    p['columns'] = [dict(new_column('P1', -.35), width=.3, depth=.3), dict(new_column('P2', .35), width=.3, depth=.3)]
    p['cases'] = [dict(id='ELU', nature='De cálculo', self_weight_factor=0., source='teste')]
    p['actions'] = [new_action('P1', 'ELU', 500.), new_action('P2', 'ELU', 500.)]
    phi = p['materials']['bar_diameter']
    p['materials']['arranjos'] = {'inferior_x': phi, 'inferior_y': phi}   # d com o Ø informado (0.7.27)
    r = analyze(validate(p))['results'][0]
    d = .4-.05-.0125
    g = next(x for x in r['design']['puncao'] if x['contorno'] == 'C′ conjunto')
    assert g['membros'] == ['P1', 'P2']
    assert g['u'] == pytest.approx(2*1.3+2*pi*2*d, rel=3e-3)
    q = 1000/20
    area = 1.0*.3+2*1.3*2*d+pi*(2*d)**2
    assert g['reducao'] == pytest.approx(q*area, rel=3e-3)
    assert g['F'] == pytest.approx(1000-q*area, rel=3e-3)
    c = checks(r)
    assert c['Punção conjunta (pilares próximos)']['estado'] in ('Atende', 'Não atende')
    assert 'contorno conjunto' in c['Punção: contorno C′']['detalhe']
    assert not [x for x in r['design']['puncao'] if x['contorno'] == 'C′']


def test_far_columns_have_no_group():
    r = analyze(example('Associada'))['results'][1]
    assert checks(r)['Punção conjunta (pilares próximos)']['estado'] == 'Não aplicável'


# ---------------------------------------------------------------- capacidade de carga e deslizamento


def test_bearing_undrained_square_and_backfill():
    # φ = 0, c = 50, Df = 0: qult = c(π + 2)(1 + 1/(π + 2)) = c(π + 3)
    p = isolada(B=2., L=2., N=400., cases=('Característica',))
    p['footing']['depth'] = 0.
    p['bearing'].update(c=50., phi=0., gamma=18.)
    r = analyze(p)['results'][0]
    assert r['bearing']['Rult'] == pytest.approx(50*(pi+3)*4, rel=1e-9)
    assert r['bearing']['FS'] == pytest.approx(50*(pi+3)*4/400, rel=1e-9)
    assert checks(r)['Capacidade de carga']['estado'] == 'Atende'
    # reaterro: γ·(Df − h)·(B·L − Ap) com o fator de peso próprio da combinação
    p['footing']['depth'] = 1.5; p['cases'][0]['self_weight_factor'] = 1.
    r = analyze(p)['results'][0]
    assert r['bearing']['reaterro'] == pytest.approx(18*(1.5-.55)*(4-.16), rel=1e-12)
    assert r['bearing']['N'] == pytest.approx(400+2*2*.55*25+18*.95*3.84, rel=1e-12)


def test_bearing_design_case_uses_gamma_m():
    p = isolada(B=2., L=2., N=1400.)
    r = analyze(p)['results'][0]
    assert r['bearing']['Rd'] == pytest.approx(r['bearing']['Rult']/2.15, rel=1e-12)


def test_bearing_unverified_without_data():
    p = isolada(); p['bearing'] = None
    assert checks(analyze(p)['results'][0])['Capacidade de carga']['estado'] == 'Não verificado'
    p = isolada(); p['footing']['depth'] = None; p['settlement'] = None
    assert checks(analyze(p)['results'][0])['Capacidade de carga']['estado'] == 'Não verificado'


def test_sliding_hand_calculation():
    # Rd = (N·tg φ + c·A′)/1,4 com φ = 30°, c = 0
    p = isolada(B=2., L=2., N=1000.)
    p['cases'][0]['finalidade'] = 'deslizamento'      # sem ela: «Não verificado» (6.2.1.1.2)
    p['actions'][0]['Hx'] = 150.
    p['actions'][0]['z'] = 0.
    r = analyze(p)['results'][0]
    assert r['sliding']['Rd'] == pytest.approx(1000*tan(radians(30))/1.4, rel=1e-12)
    assert checks(r)['Deslizamento na base']['estado'] == 'Atende'
    p['actions'][0]['Hx'] = 450.
    assert checks(analyze(p)['results'][0])['Deslizamento na base']['estado'] == 'Não atende'
