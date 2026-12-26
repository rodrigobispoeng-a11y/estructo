"""Sapata trapezoidal: volume, peso próprio variável, reaterro, seções de altura variável,
validação e equivalência com a retangular quando h0 = h. Gabaritos por contas independentes."""
import numpy as np
import pytest

from estructo.fundacoes.sapatas.sapatacalc import forma as fm
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze, resultant, _reaterro, peso_proprio
from estructo.fundacoes.sapatas.sapatacalc.design import pilar_de
from estructo.fundacoes.sapatas.sapatacalc.project import example as _example, validate
from estructo.fundacoes.sapatas.sapatacalc import plate as pl


def example(kind='Centrada'):
    # valores conferidos à mão com c = 5 cm (o padrão do programa passou a 4 cm)
    p = _example(kind)
    p['footing']['cover'] = .05
    return p



def trap(**kw):
    p = example('Trapezoidal')
    p['footing'].update(kw)
    return p


def forma(p):
    return fm.forma_de(p['footing'], [pilar_de(c) for c in p['columns']])


def test_volume_prismoide_contra_integracao_numerica():
    p = trap()
    f = forma(p)
    # 2,4² · 0,25 + 0,45/6 · (2,4² + 0,45² + 2,85²)
    assert f.volume == pytest.approx(2.4**2*.25+.45/6*(2.4**2+.45**2+2.85**2), rel=1e-12)
    n = 2000
    xs = np.linspace(-1.2, 1.2, n+1); c = (xs[:-1]+xs[1:])/2
    gx, gy = np.meshgrid(c, c)
    assert float(f.espessura(gx, gy).sum()*(2.4/n)**2) == pytest.approx(f.volume, rel=1e-5)


def test_pilar_excentrico_e_plataforma_limitada():
    p = trap(B=3., L=2.4)
    p['columns'][0]['x'] = .5
    f = forma(p)
    assert (f.px0, f.px1) == pytest.approx((.275, .725))
    bt, lt = f.plataforma
    assert f.volume == pytest.approx(3*2.4*.25+.45/6*(3*2.4+bt*lt+(3+bt)*(2.4+lt)), rel=1e-12)


def test_peso_proprio_e_campo_variavel():
    p = trap()
    p['cases'][0]['self_weight_factor'] = 1.
    f = forma(p)
    _, own = resultant(p, 'C1')
    assert own == pytest.approx(25*f.volume, rel=1e-12)
    g = peso_proprio(p, own)
    W, Wx, Wy = g.retangulo(-1.2, 1.2, -1.2, 1.2)
    assert W == pytest.approx(own, rel=2e-5) and abs(Wx) < 1e-6 and abs(Wy) < 1e-6
    # metade direita: simetria
    assert g.retangulo(0, 1.2, -1.2, 1.2)[0] == pytest.approx(own/2, rel=2e-5)
    quadrado = [(-1.2, -1.2), (1.2, -1.2), (1.2, 1.2), (-1.2, 1.2)]
    assert g.poligono(quadrado) == pytest.approx(own, rel=2e-5)
    # sobre a plataforma o peso é γ·h
    assert g.retangulo(-.2, .2, -.2, .2)[0] == pytest.approx(25*.7*.16, rel=1e-9)


def test_reaterro_sobre_faces_inclinadas():
    p = trap(depth=1.5)
    p['cases'][0]['self_weight_factor'] = 1.
    f = forma(p)
    esperado = 18*(2.4*2.4*1.5-f.volume-.16*(1.5-.7))
    assert _reaterro(p, p['cases'][0]) == pytest.approx(esperado, rel=1e-4)
    # topo abaixo da superfície só nas bordas: Df entre h0 e h
    p['footing']['depth'] = .4
    v = fm.volume_solo_acima(forma(p), .4, .16)
    n = 3000
    xs = np.linspace(-1.2, 1.2, n+1); c = (xs[:-1]+xs[1:])/2
    gx, gy = np.meshgrid(c, c)
    assert v == pytest.approx(float(np.maximum(.4-forma(p).espessura(gx, gy), 0).sum()*(2.4/n)**2), rel=1e-3)


def test_area_da_secao_inclinada():
    f = forma(trap())
    s = .8                                  # corte na face inclinada em x
    a = (1.2-s)/(1.2-.225)
    oy = (2.4-.45)/2
    esperado = .25*2.4+(.7-.25)*(a*2.4-a*a*oy)
    assert f.area_secao(0, s) == pytest.approx(esperado, rel=1e-6)
    assert f.area_secao(1, 0.) == pytest.approx(.25*2.4+.45*(2.4-oy), rel=1e-6)


def test_h0_igual_a_h_reproduz_a_retangular():
    for rigido in (True, False):
        r = example('Trapezoidal'); r['footing'].update(shape='Retangular', h0=None, folga=None)
        t = example('Trapezoidal'); t['footing'].update(h0=t['footing']['h'])
        for q in (r, t):
            q['rigid_contact'] = rigido
            q['cases'][0]['self_weight_factor'] = q['cases'][1]['self_weight_factor'] = 1.
        ar, at = analyze(r), analyze(t)
        for x, y in zip(ar['results'], at['results']):
            cx = {c['verificacao']: c for c in x['checks']}
            cy = {c['verificacao']: c for c in y['checks'] if c['verificacao'] != 'Geometria da sapata trapezoidal'}
            assert cx.keys() == cy.keys()
            for k in cx:
                assert cx[k]['estado'] == cy[k]['estado'], k
            if x['design']:
                for k, a in x['design']['armaduras'].items():
                    assert y['design']['armaduras'][k]['req'] == pytest.approx(a['req'], rel=2e-3), k


def test_placa_espessura_por_elemento():
    m = pl.malha_para(2., 2., 10)
    kv = np.full(m.nos, 2e4)
    f = np.zeros(m.nos); f[m.nos//2] = 500.
    a = pl.resolver(m, kv, f, 3e7, .5)
    b = pl.resolver(m, kv, f, 3e7, np.full(m.nx*m.ny, .5))
    assert np.allclose(a.w, b.w) and np.allclose(a.mx, b.mx)
    c = pl.resolver(m, kv, f, 3e7, np.full(m.nx*m.ny, .5*2**(1/3)))   # D dobra: o mesmo que E dobrar
    d = pl.resolver(m, kv, f, 6e7, .5)
    assert np.allclose(c.w, d.w) and np.allclose(c.mx, d.mx)


def test_exemplo_completo_e_verificacoes_novas():
    for rigido in (True, False):
        p = example('Trapezoidal'); p['rigid_contact'] = rigido
        a = analyze(p)
        calc = next(r for r in a['results'] if r['nature'] == 'De cálculo')
        nomes = {c['verificacao']: c for c in calc['checks']}
        assert nomes['Geometria da sapata trapezoidal']['estado'] == 'Atende'
        assert calc['design']['forma']['h0'] == .25
        anc = calc['design']['ancoragem'][0]
        assert 'h0 = 0.250' in nomes['Ancoragem das armaduras']['detalhe']
        assert anc['disponivel'] == pytest.approx((anc['c']-.7-.05 if anc['c'] > .7 else anc['c']-.05)+(.25-.1))


def test_geometria_fora_da_pratica():
    p = example('Trapezoidal'); p['footing']['h0'] = .2         # h/3 = 0,233
    calc = next(r for r in analyze(p)['results'] if r['nature'] == 'De cálculo')
    c = next(c for c in calc['checks'] if c['verificacao'] == 'Geometria da sapata trapezoidal')
    assert c['estado'] == 'Não atende'
    p = example('Trapezoidal'); p['footing'].update(B=1.4, L=1.4, h=.9, h0=.3)   # faces a ~63°
    calc = next(r for r in analyze(p)['results'] if r['nature'] == 'De cálculo')
    c = next(c for c in calc['checks'] if c['verificacao'] == 'Geometria da sapata trapezoidal')
    assert c['estado'] == 'Não atende' and 'fôrma' in c['detalhe']


@pytest.mark.parametrize('mudanca, msg', [
    (dict(h0=.8), 'h0 não pode passar de h'),
    (dict(h0=.08), 'h0/2'),
    (dict(folga=1.5), 'plataforma'),
    (dict(h0=None), 'h0'),
])
def test_validacao(mudanca, msg):
    p = trap(**mudanca)
    with pytest.raises(ValueError, match=msg):
        validate(p)


def test_trapezoidal_associada_aceita_e_retangular_sem_h0():
    p = example('Associada'); p['footing'].update(shape='Trapezoidal', h0=.3, folga=.025)
    validate(p)
    p = example(); p['footing']['h0'] = .3
    with pytest.raises(ValueError, match='vazios'):
        validate(p)


def test_busca_de_puncao_sem_armadura_de_flexao_nao_divide_por_zero():
    # pilar-parede 0,22 × 2,20 com carga e momento muito grandes: a flexão não gera arranjo nas
    # duas direções, ρ = 0 e τRd1 = 0; antes a busca complementar (EC2/fib) dividia por zero e a
    # análise caía
    p = trap(B=3., L=4., h=.9, h0=.4, folga=.05, depth=1.9)
    p['materials'].update(bar_diameter=20, transverse_reinforcement=False)
    bx, by = .22, 2.2
    p['columns'][0].update(width=bx, depth=by, vertices=[[-bx/2, -by/2], [bx/2, -by/2], [bx/2, by/2], [-bx/2, by/2]])
    p['cases'] = [dict(id='ELU', nature='De cálculo', self_weight_factor=1.4, source='teste')]
    p['actions'] = [dict(case='ELU', column='P1', z=.9, N=40000., Hx=-4.9, Hy=147., Mx=-8455., My=-13.3, Mz=0.)]
    r = analyze(validate(p))['results'][0]
    ck = {c['verificacao']: c for c in r['checks']}
    busca = ck['Punção: busca do perímetro crítico a ≤ 2d (complementar EC2/fib)']
    assert busca['estado'] == 'Não verificado'
    assert 'ρ = 0' in busca['detalhe']


def _pilar_parede(N, Mx):
    p = trap(B=3., L=4., h=.9, h0=.4, folga=.05, depth=1.9)
    p['materials'].update(bar_diameter=20, transverse_reinforcement=False)
    bx, by = .22, 2.2
    p['columns'][0].update(width=bx, depth=by, vertices=[[-bx/2, -by/2], [bx/2, -by/2], [bx/2, by/2], [-bx/2, by/2]])
    p['cases'] = [dict(id='ELU', nature='De cálculo', self_weight_factor=1.4, source='teste')]
    p['actions'] = [dict(case='ELU', column='P1', z=.9, N=N, Hx=-4.9, Hy=147., Mx=Mx, My=-13.3, Mz=0.)]
    return {c['verificacao']: c for c in analyze(validate(p))['results'][0]['checks']}


def test_flexao_trapezoidal_comprime_tambem_as_rampas():
    # plataforma estreita (pilar-parede 0,22 m + 2 × 5 cm): com a zona comprimida só na largura
    # da plataforma não havia solução (falso "Não atende"); as rampas junto a ela também comprimem
    ck = _pilar_parede(8716.4, -1842.4)
    fl = ck['Flexão e armaduras']
    assert fl['estado'] == 'Atende'


def test_flexao_secao_real_igual_a_retangular_na_secao_de_altura_constante():
    from estructo.fundacoes.sapatas.sapatacalc import design as dz
    mat = dz.Materiais(30., 500., 1.4, 1.15, 12.5, 1.)
    u = np.linspace(-1., 1., 2001)
    a = dz.armadura_flexao(500., 2., .72, .8, mat)
    b = dz.armadura_flexao_secao(500., u, np.full_like(u, .8), .72, mat)
    assert b['As'] == pytest.approx(a['As'], rel=1e-9)
    assert b['x_d'] == pytest.approx(a['x_d'], rel=1e-9)
    assert b['b_c'] == pytest.approx(2.)


def test_flexao_secao_real_trapezoidal_entre_plataforma_e_largura_toda():
    # plataforma 0,50 m (h = 0,80) e rampas até h0 = 0,30 a ±1 m; tensão 0,9·αc·fcd quando o bloco
    # passa da plataforma (17.2.2): x/d menor que só na plataforma e maior que na largura toda
    from estructo.fundacoes.sapatas.sapatacalc import design as dz
    mat = dz.Materiais(30., 500., 1.4, 1.15, 12.5, 1.)
    u = np.linspace(-1., 1., 4001)
    t = np.where(abs(u) <= .25, .8, .3+.5*(1-abs(u))/.75)
    so_plat = dz.armadura_flexao(900., .5, .72, .8, mat)
    toda = dz.armadura_flexao(900., 2., .72, .8, mat)
    real = dz.armadura_flexao_secao(900., u, t, .72, mat)
    assert toda['x_d'] < real['x_d'] < so_plat['x_d']
    assert .5 < real['b_c'] < 2.
    # equilíbrio: As·fyd = 0,9·αc·fcd·Ac
    ac, lam = .85, .8
    y = real['x_d']*lam*.72
    Ac = float(np.trapezoid(np.clip(t-(.8-y), 0., None), u))
    assert real['As']*mat.fyd == pytest.approx(.9*ac*mat.fcd*Ac, rel=1e-6)


def test_puncao_busca_com_rho_nulo_devolve_none():
    from estructo.fundacoes.sapatas.sapatacalc import design as dz
    assert dz.puncao_busca(None, None, .8, 3., 4., None, 0.) is None


def test_peso_no_poligono_igual_ao_teste_celula_a_celula():
    """0.7.25: o peso próprio variável dentro de um contorno de punção (busca a ≤ 2d) é o mesmo,
    número a número, do teste de cada célula contra cada aresta (versão anterior, mais lenta)."""
    from estructo.fundacoes.sapatas.sapatacalc.design import contorno_offset
    f = forma(trap(h=.75, h0=.55))
    peso = fm.PesoVariavel(f, 25.)
    p = pilar_de(trap()['columns'][0])
    for a in (.02, .17, .35, .6, 1.2):
        poly = contorno_offset(p, a)
        xs, ys = [q[0] for q in poly], [q[1] for q in poly]
        i0, i1 = max(np.searchsorted(peso.xs, min(xs))-1, 0), np.searchsorted(peso.xs, max(xs))+1
        j0, j1 = max(np.searchsorted(peso.ys, min(ys))-1, 0), np.searchsorted(peso.ys, max(ys))+1
        gx, gy, q = peso.gx[j0:j1, i0:i1], peso.gy[j0:j1, i0:i1], peso.q[j0:j1, i0:i1]
        dentro = np.ones(gx.shape, dtype=bool)
        for (px, py), (qx, qy) in zip(poly, poly[1:]+poly[:1]):
            dentro &= (qx-px)*(gy-py)-(qy-py)*(gx-px) >= -1e-12
        da = (peso.xs[1]-peso.xs[0])*(peso.ys[1]-peso.ys[0])
        assert peso.poligono(poly) == float(q[dentro].sum()*da)
