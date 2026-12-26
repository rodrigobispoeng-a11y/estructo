"""Placa sobre molas e recalques contra soluções independentes: viga infinita de Hetényi (1946),
corpo rígido sobre molas uniformes, fatores de Steinbrenner tabelados (Bowles, 1996, Tab. 5-2) e o
recalque no centro de quadrado flexível em semiespaço (Is·4 = 1,122)."""
import numpy as np
import pytest
from estructo.fundacoes.sapatas.sapatacalc import plate as pl
from estructo.fundacoes.sapatas.sapatacalc import settlement as rc
from estructo.fundacoes.sapatas.sapatacalc.project import example, validate
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze


def test_hetenyi_infinite_beam_bilateral_springs():
    E, h, B, Lg, kv, P = 25e6, .5, 1., 30., 20000., 500.
    I = B*h**3/12
    lam = (kv*B/(4*E*I))**.25
    m = pl.Malha(Lg, B, 300, 4)
    f = pl.cargas_nodais(m, [pl.CargaPilar(0, 0, .02, B, P, 0, 0)])
    r = pl.resolver(m, np.full(m.nos, kv), f, E, h, nu=0., max_iter=1)
    c = r.coords
    k = np.argmin(np.abs(c[:, 0])+np.abs(c[:, 1]))
    assert r.w[k] == pytest.approx(P*lam/(2*kv*B), rel=.01)
    assert r.mx[k]*B == pytest.approx(P/(4*lam), rel=.02)


def test_uniform_load_uniform_springs_rigid_translation():
    m = pl.Malha(3., 2., 12, 8)
    kv, q = 30000., 80.
    r = pl.resolver(m, np.full(m.nos, kv), q*m.areas(), 30e6, .6)
    assert np.allclose(r.w, q/kv, rtol=1e-8)
    assert np.allclose(r.mx, 0, atol=1e-6) and np.allclose(r.my, 0, atol=1e-6)


def test_tensionless_springs_and_equilibrium():
    m = pl.Malha(4., 2., 24, 12)
    f = pl.cargas_nodais(m, [pl.CargaPilar(1.4, 0., .4, .4, 500., 0., 150.)])
    r = pl.resolver(m, np.full(m.nos, 20000.), f, 25e6, .5)
    assert r.reacao_total == pytest.approx(500., rel=1e-7)
    assert not r.contato.all()            # levantou do lado oposto
    assert (r.pressao >= 0).all()


def test_nodal_loads_preserve_force_and_moment():
    m = pl.Malha(4., 2., 10, 6)
    f = pl.cargas_nodais(m, [pl.CargaPilar(.37, -.21, .4, .3, 300., 40., 25.)])
    xy = m.coordenadas()
    assert f.sum() == pytest.approx(300.)
    assert (f*xy[:, 0]).sum() == pytest.approx(300*.37+25., rel=1e-9)     # ex = My/N
    assert (f*xy[:, 1]).sum() == pytest.approx(300*(-.21)-40., rel=1e-9)  # ey = −Mx/N


@pytest.mark.parametrize('m,n,i1,i2', [(1., 1., .142, .083), (1., 5., .437, .031)])
def test_steinbrenner_factors(m, n, i1, i2):
    # Bowles (1996), Tab. 5-2 (3 casas) e, com M = 1, a forma fechada de Steinbrenner escrita à mão:
    # F1 = (2/π)·ln[(1 + √2)·√(1 + N²)/(1 + √(2 + N²))], F2 = N/(2π)·atan[1/(N·√(2 + N²))]
    # (auditoria TST-09: a tolerância de 1e-3 deixava 3 % de folga em F2)
    import math
    f1, f2 = rc._f1_f2(m, n)
    assert float(f1) == pytest.approx(i1, abs=1e-3) and float(f2) == pytest.approx(i2, abs=1e-3)
    f1_mao = 2/math.pi*math.log((1+math.sqrt(2))*math.sqrt(1+n*n)/(1+math.sqrt(2+n*n)))
    f2_mao = n/(2*math.pi)*math.atan(1/(n*math.sqrt(2+n*n)))
    assert float(f1) == pytest.approx(f1_mao, rel=1e-9) and float(f2) == pytest.approx(f2_mao, rel=1e-9)


def test_square_center_half_space():
    camadas = [rc.CamadaSolo(0, 1e4, 10., 0.)]
    w = rc.recalque_ponto(0, 0, 2, 2, 100, camadas, 0, 1e4)
    assert w/(100*2/10000) == pytest.approx(1.122, abs=2e-3)


def test_layer_superposition_equals_single_layer():
    a = [rc.CamadaSolo(0, 3, 15., .3), rc.CamadaSolo(3, 8, 15., .3)]
    b = [rc.CamadaSolo(0, 8, 15., .3)]
    assert rc.recalque_ponto(.3, .2, 2, 3, 120, a, 1, 8) == pytest.approx(
        rc.recalque_ponto(.3, .2, 2, 3, 120, b, 1, 8), rel=1e-12)


def test_calibrated_springs_stiffer_at_corners():
    p = example('Associada')
    m = pl.malha_para(6, 2, 20)
    kv = rc.kv_calibrated(dict(p['settlement'], depth=p['footing']['depth']), 6, 2, m.coordenadas())
    assert kv.max() > 1.5*kv.min()
    assert kv[0] == pytest.approx(kv.max())


def test_plate_model_full_analysis_and_settlement():
    p = example('Associada'); p['rigid_contact'] = False
    a = analyze(p)
    c1 = a['results'][0]
    assert c1['plate']['reacao'] == pytest.approx(600., rel=1e-8)
    # TST-08 (0.7.22): o recalque máximo é o maior deslocamento nodal da placa (com o alívio γ·Df)
    assert c1['settlement']['wmax'] == pytest.approx(max(c1['plate']['w_recalque'])) and c1['settlement']['wmax'] > 1
    est = {c['verificacao']: c['estado'] for c in c1['checks']}
    assert est['Recalques (ELS)'] == 'Atende'
    assert a['results'][1]['design']['modelo'] == 'placa'


def test_informed_kv_requires_source():
    p = example('Associada'); p['rigid_contact'] = False
    p['plate'].update(kv_mode='Informado', kv=20000., kv_source='')
    r = analyze(p)['results'][0]
    assert r['error'] and 'procedência' in r['error']
    p['plate']['kv_source'] = 'ensaio de placa'
    assert analyze(validate(p))['results'][0]['error'] is None


def test_stiff_plate_on_uniform_springs_reproduces_rigid_contact():
    """Placa muito rígida sobre molas uniformes só de compressão = contato afim unilateral."""
    from estructo.fundacoes.sapatas.sapatacalc.contact import solve_contact
    B, L, N, My = 3., 2., 600., 400.          # e = 0,667 m > B/6: descolamento parcial
    m = pl.Malha(B, L, 60, 40)
    f = pl.cargas_nodais(m, [pl.CargaPilar(0., 0., .4, .4, N, 0., My)])
    r = pl.resolver(m, np.full(m.nos, 20000.), f, 1e12, .6)
    c = solve_contact(B, L, N, 0., My)
    assert r.pressao.max() == pytest.approx(c.qmax, rel=.02)
    area = (m.areas()*r.contato).sum()
    assert area == pytest.approx(c.area, rel=.03)


def test_fatoracao_reaproveitada_da_o_mesmo_resultado():
    """0.7.25: com o dicionário de fatorações, as matrizes repetidas (mesmas molas e contato) são
    fatoradas uma vez; o resultado é o mesmo, número a número, do spsolve a cada iteração."""
    m = pl.Malha(3., 2., 24, 16)
    kv = np.full(m.nos, 30000.)
    cargas = [[pl.CargaPilar(.4, .1, .3, .3, 900., 40., 260.)],
              [pl.CargaPilar(.4, .1, .3, .3, 600., 10., 300.)]]
    fat, iteracoes = {}, 0
    for c in cargas:
        f = pl.cargas_nodais(m, c)
        r0 = pl.resolver(m, kv, f, 25e6, .6)
        r1 = pl.resolver(m, kv, f, 25e6, .6, fatoracoes=fat)
        assert r0.iteracoes == r1.iteracoes > 1
        for nome in ('w', 'pressao', 'mx', 'my', 'mxy', 'contato'):
            assert np.array_equal(getattr(r0, nome), getattr(r1, nome))
        iteracoes += r1.iteracoes
    assert 0 < len(fat) < iteracoes     # a 1ª iteração (todas as molas ativas) é comum às duas
