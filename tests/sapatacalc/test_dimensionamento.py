"""Flexão, cortante e punção contra contas manuais independentes (fórmulas fechadas da estática
e da NBR 6118:2026), sem usar a função testada para gerar o valor esperado."""
# Estructo (Q.9g4): fora deste arquivo test_bitola_subida_vale_para_todo_o_memorial (dependem de armacao/memorial/auditoria do SapataCalc, que
# não vieram para o Estructo; o desenho da sapata é o aplicacoes/sapata.py).

from math import sqrt, pi
import pytest
from estructo.fundacoes.sapatas.sapatacalc.project import example as _example, new_column, new_action, validate
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.fundacoes.sapatas.sapatacalc.contact import solve_contact
from estructo.fundacoes.sapatas.sapatacalc import design as dz


def example(kind='Centrada'):
    # valores conferidos à mão com c = 5 cm (o padrão do programa passou a 4 cm)
    p = _example(kind)
    p['footing']['cover'] = .05
    return p



def isolada(B=2., L=2., h=.55, N=1400., bx=.4, by=.4):
    p = example()
    p['footing'].update(B=B, L=L, h=h)
    p['columns'][0].update(width=bx, depth=by)
    p['cases'] = [dict(id='ELU', nature='De cálculo', self_weight_factor=0., source='teste')]
    p['actions'] = [new_action('P1', 'ELU', N=N)]
    p['soil'].update(limit=0.)
    return validate(p)


def checks(r):
    return {c['verificacao']: c for c in r['checks']}


def test_ceb70_s1_moment_and_steel_hand_calculation():
    # σ = 1400/4 = 350 kPa; xA = c + 0,15ap = 0,8 + 0,06; M1 = σ·L·xA²/2
    r = analyze(isolada())['results'][0]
    s = r['design']['secoes'][0]
    assert r['design']['classificacao'] == 'Rígida'
    assert s['M'] == pytest.approx(350*2*.86**2/2, rel=1e-9)
    # barras em x na camada externa: d_x = 0,55 − 0,05 − 0,0125/2 (E8); diagrama retangular
    # (αc = 0,85, λ = 0,8), fcd = 30/1,4 MPa
    d, M = .49375, 350*2*.86**2/2
    fcd, fyd = 30/1.4*1000, 500/1.15*1000
    lx = d-sqrt(d*d-2*M/(.85*fcd*2))
    As = M/(fyd*(d-lx/2))
    arm = r['design']['armaduras']['inferior_x']
    assert arm['calc'] == pytest.approx(As*1e4, rel=1e-9)
    assert arm['minimo'] == pytest.approx(.0015*2*.55*1e4, rel=1e-9)
    assert arm['req'] == pytest.approx(max(As*1e4, 16.5), rel=1e-9)
    c = checks(r)
    assert c['Punção: contorno C′']['estado'] == 'Não aplicável'
    assert c['Cortante (uma direção)']['estado'] == 'Não aplicável'


def test_compression_diagonal_contour_c():
    # τSd = (N − σ·ap·bp)/(u0·d); τRd2 = 0,27·(1 − fck/250)·fcd
    r = analyze(isolada())['results'][0]
    pc = next(x for x in r['design']['puncao'] if x['contorno'] == 'C')
    assert pc['tau_sd'] == pytest.approx((1400-350*.16)/(1.6*.4875), rel=1e-9)
    assert pc['tau_rd'] == pytest.approx(.27*(1-30/250)*30/1.4*1000, rel=1e-12)


def test_flexible_punching_c1_inside_footing():
    # sapata grande e fina: C′ inteiro dentro da base
    p = isolada(B=4., L=4., h=.4, N=1000.)
    r = analyze(p)['results'][0]
    assert r['design']['classificacao'] == 'Flexível'
    d = .4-.05-.0125
    pc = next(x for x in r['design']['puncao'] if x['contorno'] == 'C′')
    u = 4*.4+2*pi*2*d
    area = .4**2+4*.4*2*d+pi*(2*d)**2
    sigma = 1000/16
    assert pc['u'] == pytest.approx(u, rel=3e-3)           # arcos como polígonos de 16 lados por quadrante
    assert pc['reducao'] == pytest.approx(sigma*area, rel=3e-3)
    assert pc['tau_sd'] == pytest.approx((1000-sigma*area)/(u*d), rel=5e-3)
    assert pc['tau_rd'] > 0     # τRd1 conferido à mão em test_oraculos_auditoria (TST-01)


def test_one_way_shear_section_at_d():
    p = isolada(B=4., L=4., h=.4, N=1000.)
    r = analyze(p)['results'][0]
    d = .4-.05-.0125/2       # corte em x: barras em x, camada externa (E8)
    corte = next(c for c in r['design']['cortes'] if c['eixo'] == 'x' and c['s'] > 0)
    # V = σ·L·(c − d), c = 1,8 m
    assert corte['V'] == pytest.approx(1000/16*4*(1.8-d), rel=1e-9)
    assert corte['tipo'].startswith('laje')
    fctd = .7*.3*30**(2/3)/1.4*1000
    k = 1.6-d
    rho1 = corte['rho1']
    assert corte['VRd'] == pytest.approx(.25*fctd*k*(1.2+40*rho1)*4*d, rel=1e-9)


def test_associated_section_scan_matches_beam_statics():
    p = example('Associada')
    r = analyze(p)['results'][1]
    sec = r['design']['secoes']
    # carga 2×420 kN, q = 840/6 = 140 kN/m; momento máximo positivo sob o pilar (centro):
    # cantiléver de 1,5 m com a metade da carga do pilar distribuída em 0,2 m
    mpos = max(s['M'] for s in sec)
    assert mpos == pytest.approx(140*1.5**2/2-210*.1, rel=1e-6)
    mneg = min(s['M'] for s in sec)
    assert mneg == pytest.approx(0., abs=1e-6)


def test_section_moment_both_sides_agree_with_eccentric_contact():
    p = isolada(N=1000.)
    p['actions'][0]['My'] = 150.
    c = solve_contact(2, 2, 1000, 0, 150)
    campo = dz.CampoRigido(c, 2, 2, 0.)
    carga = dz.CargaPilar(dz.Pilar('P1', 0, 0, .4, .4), 1000, 0, 150)
    for s in (-.5, -.1, .0, .13, .7):
        Vd, Md = dz.esforcos_corte(campo, [carga], 0, s, 1, 2, 2)
        Ve, Me = dz.esforcos_corte(campo, [carga], 0, s, -1, 2, 2)
        assert Vd == pytest.approx(-Ve, abs=1e-6)
        assert Md == pytest.approx(Me, abs=1e-6)


def test_rotated_square_column_equals_aligned():
    # quadrado girado 45°: mesma área, caixa a√2 × a√2 → retângulo equivalente a × a; contorno C
    # com u = 4a e C′ com 4a + 2π·2d, como no pilar alinhado
    p = isolada(B=4., L=4., h=.4, N=1000.)
    r0 = analyze(p)['results'][0]['design']
    p['columns'][0]['angle'] = 45.
    r1 = analyze(p)['results'][0]['design']
    assert r1['armaduras']['inferior_x']['req'] == pytest.approx(r0['armaduras']['inferior_x']['req'], rel=1e-9)
    for a, b in zip(r0['puncao'], r1['puncao']):
        assert b['u'] == pytest.approx(a['u'], rel=2e-3)
        assert b['tau_sd'] == pytest.approx(a['tau_sd'], rel=5e-3)
    assert r1['equivalentes'][0]['bx'] == pytest.approx(.4, rel=1e-12)


def test_materials_missing_is_unverified():
    p = isolada(); p['materials'] = None
    r = analyze(p)['results'][0]
    assert checks(r)['Flexão e armaduras']['estado'] == 'Não verificado'
    assert 'materiais' in checks(r)['Flexão e armaduras']['detalhe']


def test_insufficient_height_fails_punching():
    p = isolada(B=4., L=4., h=.25, N=1500.)
    p['materials']['transverse_reinforcement'] = False      # sem armadura de punção
    r = analyze(p)['results'][0]
    assert checks(r)['Punção: contorno C′']['estado'] == 'Não atende'
    assert r['global_state'] == 'NÃO ATENDE'


def test_classificacao_associada_bastos_exemplo9():
    """Bastos (2019), Sapatas de Fundação, Exemplo 9: maior balanço c = 162,5 cm (face do pilar P2
    à borda), h ≥ 2c/3 = 108,3 cm para ser rígida; com h = 85 cm a associada é flexível."""
    from estructo.fundacoes.sapatas.sapatacalc import structure as st
    from estructo.fundacoes.sapatas.sapatacalc.design import Pilar
    p1 = Pilar('P1', -4.05+.175, 0., .30, .45)
    p2 = Pilar('P2', -4.05+.175+6.10, 0., .40, .40)
    cl = st.classificar_associada(8.10, 2.10, [p1, p2], .85)
    assert cl['c_x'] == pytest.approx(1.625)
    assert cl['c_y'] == pytest.approx(.85)
    assert cl['h_min'] == pytest.approx(1.0833, abs=1e-4)
    assert cl['classificacao'] == 'Flexível'
    assert st.classificar_associada(8.10, 2.10, [p1, p2], 1.10)['classificacao'] == 'Rígida'


def test_bitola_escolhida_na_malha():
    """materials.arranjos troca a bitola da malha com a mesma As exigida; a altura útil passa a
    usar a maior bitola da malha inferior (a favor da segurança)."""
    from estructo.fundacoes.sapatas.sapatacalc.project import clone
    base = example('Associada')
    r0 = analyze(base)['results'][1]['design']
    p = clone(base)
    p['materials']['arranjos'] = {'inferior_x': 20., 'inferior_y': 16.}
    validate(p)
    r1 = analyze(p)['results'][1]['design']
    a0, a1 = r0['armaduras']['inferior_x'], r1['armaduras']['inferior_x']
    assert a0['phi'] == 12.5 and a1['phi'] == 20.
    assert r1['armaduras']['inferior_y']['phi'] == 16.
    assert r1['d'] < r0['d']                                  # d com Ø20
    assert a1['As'] >= a1['req'] - 1e-9 and a1['req'] >= a0['req'] - 1e-9
    p['materials']['arranjos'] = {'inferior_x': 13.}
    with pytest.raises(ValueError):
        validate(p)


def test_bitola_escolhida_igual_a_do_projeto_nao_sobe():
    """Ø escolhido no detalhamento igual ao Ø do projeto é escolha, não automático: fica 12,5 mesmo
    com s < 10 cm; sem a escolha o programa passa ao Ø16 (bitola automática até s ≥ 10 cm)."""
    from estructo.fundacoes.sapatas.sapatacalc.project import clone
    p = isolada(B=2.5, L=2.5, h=.6, N=3500.)
    p['materials']['bar_diameter'] = 12.5
    auto = analyze(p)['results'][0]['design']['armaduras']
    assert auto['inferior_x']['phi'] == 16. and auto['inferior_x']['s'] >= .10
    q = clone(p)
    q['materials']['arranjos'] = {'inferior_x': 12.5, 'inferior_y': 12.5}
    validate(q)
    fixo = analyze(q)['results'][0]['design']['armaduras']
    for k in ('inferior_x', 'inferior_y'):
        assert fixo[k]['phi'] == 12.5 and fixo[k]['s'] < .10
        assert fixo[k]['As'] >= fixo[k]['req'] - 1e-9


def test_malha_cobre_o_tirante_das_bielas():
    """Isolada rígida alongada em que o tirante de Blévot pede mais que a flexão (CEB-70): a malha
    inferior passa a As ≥ T/fyd, com T = P·(A − ap)/(8d) para carga centrada (Bastos, 2019, 1.6.6),
    e «Bielas e tirantes» atende. Antes ficava 13,5 cm² contra T/fyd = 14,2 cm²."""
    p = isolada(B=2.0, L=1.15, h=.7, N=2250., bx=.6, by=.19)
    p['materials']['bar_diameter'] = 12.5
    r = analyze(p)['results'][0]
    d = r['design']['d']
    T = 2250.*(2.0-.6)/(8*d)
    fyd = 500e3/1.15
    a = r['design']['armaduras']['inferior_x']
    assert T == pytest.approx(617.6, abs=.5)
    assert a['req']*1e-4 == pytest.approx(T/fyd, rel=1e-3)
    assert a['As']*1e-4*fyd >= T-1e-6
    assert 'tirante das bielas' in a['nota']
    assert checks(r)['Bielas e tirantes']['estado'] == 'Atende'




def test_associada_momento_negativo_transversal_entre_linhas_de_pilares():
    """Quatro pilares em duas linhas (x = ±2 m) numa sapata 6 × 8 m, N = 2000 kN cada, pressão
    uniforme q = 8000/48 kN/m². No corte x = 0, a metade direita: solo q·8·3²/2 = 6000 kN·m e pilares
    2·2000·2 = 8000 kN·m, M = −2000 kN·m (tração no topo). Antes da 0.7.28 só a direção longitudinal
    (y) procurava momento negativo, e a malha superior em x não aparecia (auditoria independente)."""
    p = example('Centrada')
    p['footing'].update(B=6., L=8., h=1.2)
    p['columns'] = [new_column(n, x, y) for n, x, y in (('P1', -2, -3), ('P2', 2, -3), ('P3', -2, 3), ('P4', 2, 3))]
    p['cases'] = [dict(id='ELU', nature='De cálculo', self_weight_factor=0., source='teste')]
    p['actions'] = [new_action(c['id'], 'ELU', N=2000.) for c in p['columns']]
    p['soil'].update(limit=0.)
    r = analyze(validate(p))['results'][0]
    sec = [s for s in r['design']['secoes'] if s['eixo'] == 'x' and 'superior' in s['ref']]
    assert len(sec) == 1
    assert sec[0]['M'] == pytest.approx(-2000., rel=1e-6)
    assert sec[0]['s'] == pytest.approx(0., abs=.02)
    assert 'superior_x' in r['design']['armaduras']
    assert checks(r)['Armadura superior (tração no topo)']['estado'] != 'Não aplicável'


def test_associada_sem_negativo_transversal_com_uma_linha_de_pilares():
    """Pilares numa linha só (x = 0): na transversal só há balanços, sem momento negativo."""
    p = example('Centrada')
    p['footing'].update(B=3., L=8., h=1.0)
    p['columns'] = [new_column(n, 0., y) for n, y in (('P1', -2.5), ('P2', 2.5))]
    p['cases'] = [dict(id='ELU', nature='De cálculo', self_weight_factor=0., source='teste')]
    p['actions'] = [new_action(c['id'], 'ELU', N=1500.) for c in p['columns']]
    p['soil'].update(limit=0.)
    r = analyze(validate(p))['results'][0]
    assert 'superior_x' not in r['design']['armaduras']
