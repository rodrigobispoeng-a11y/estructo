"""Oráculo externo: manuais de engenharia GEO5 n.º 9 e n.º 10 (Fine, atualização 05/2020).

Sapata concêntrica 2,00 × 2,00 × 1,00 m, pilar 0,50 × 0,50 m, base a 2,0 m da superfície final,
reaterro γ = 20 kN/m³, areia S-F (γ = 17,5 kN/m³, φ′ = 29,5°, c′ = 0), C20/25, cobrimento 60 mm,
8 cargas no topo da sapata (4 de projeto e 4 de serviço). Resultados do manual: Rd = 545,22 kPa e
σ = 532,59 kPa na carga 2 (EC7, DA1-2, γφ = 1,25), As,req = 2425,8 mm² (EC2, mínima).

O GEO5 usa o eixo z para baixo: na base, Mx + t·Hy e My − t·Hx. O app usa z para cima (Mx − z·Hy e
My + z·Hx), por isso Mx e Hx entram com o sinal trocado (mesmas excentricidades em módulo).
Auditoria completa: thread «Auditar dimensionamento contra manuais GEO5» (02/11/2026)."""
from math import atan, degrees, exp, hypot, pi, radians, sin, tan

import pytest

from estructo.fundacoes.sapatas.sapatacalc import analysis as an
from estructo.fundacoes.sapatas.sapatacalc import bearing as bc
from estructo.fundacoes.sapatas.sapatacalc import project as pj
from estructo.fundacoes.sapatas.sapatacalc.settlement import young_de_edometrico

CARGAS = [  # N, Mx, My, Hx, Hy, tipo (GEO5 EM9, janela «Carga»)
    (2500, 150, 200, 100, 75, 'D'), (1755, 92, 114, 57, 43, 'S'), (2170, 110, 165, 85, 60, 'D'),
    (1523, 77, 116, 59, 42, 'S'), (1850, 105, 120, 65, 30, 'D'), (1295, 74, 86, 32, 13, 'S'),
    (1920, 135, 160, 95, 70, 'D'), (1637, 96, 108, 64, 23, 'S')]
PHI_D = degrees(atan(tan(radians(29.5))/1.25))      # EC7 DA1-2, M2


def projeto_geo5(backfill=20.):
    p = pj.example('Centrada')
    p['name'] = 'GEO5 EM9/EM10'
    p['footing'].update(B=2., L=2., h=1., cover=.06, concrete_weight=23., depth=2., backfill_gamma=backfill)
    p['columns'][0].update(width=.5, depth=.5, vertices=[[-.25, -.25], [.25, -.25], [.25, .25], [-.25, .25]])
    p['cases'], p['actions'] = [], []
    for i, (N, Mx, My, Hx, Hy, k) in enumerate(CARGAS, 1):
        cid = f'L{i}{k}'
        p['cases'].append(dict(id=cid, nature='De cálculo' if k == 'D' else 'Característica',
                               self_weight_factor=1.4 if k == 'D' else 1., source='GEO5 EM9'))
        p['actions'].append(dict(case=cid, column='P1', N=float(N), Hx=-float(Hx), Hy=float(Hy),
                                 Mx=-float(Mx), My=float(My), Mz=0., z=1.))
    p['soil'].update(limit=1000.)
    p['bearing'] = dict(c=0., phi=29.5, gamma=17.5, gamma_sat=18., water_depth=None, depth_factors=False,
                        source='GEO5 EM9')
    p['materials'].update(fck=20., fyk=500., bar_diameter=16., column_bar_diameter=12.5)
    p['settlement'].update(relief_unit_weight=17.5, limit=60.,
                           layers=[dict(top=0., bottom=30., Eoed=15.5, E=round(young_de_edometrico(15.5, .3), 3),
                                        nu=.3, description='S-F (GEO5 EM10)')])
    return p


def qult_ec7(phi, q, gamma, b_, l_, V, Hb, H):
    """EC7, Anexo D (drenado, c′ = 0), sem fatores de profundidade: a formulação do GEO5."""
    t = tan(radians(phi))
    nq = exp(pi*t)*tan(radians(45+phi/2))**2
    ng = 2*(nq-1)*t
    b, l = min(b_, l_), max(b_, l_)
    r = b/l
    m = (2+1/r)/(1+1/r)*(1-(Hb/H)**2)+(2+r)/(1+r)*(Hb/H)**2
    base = 1-H/V
    return q*nq*(1+r*sin(radians(phi)))*base**m+.5*gamma*b*ng*(1-.3*r)*base**(m+1)


@pytest.fixture(scope='module')
def analise():
    return an.analyze(projeto_geo5())


def _caso(analise, cid):
    return next(r for r in analise['results'] if r['case'] == cid)


def test_pressao_na_area_efetiva_igual_ao_geo5(analise):
    b = _caso(analise, 'L2S')['bearing']
    assert b['N'] == pytest.approx(1922., abs=.05)          # 1755 + 92 (sapata) + 75 (reaterro γ = 20)
    assert b['reaterro'] == pytest.approx(75., abs=1e-9)
    assert b['B_ef'] == pytest.approx(1.8595, abs=1e-4)
    assert b['L_ef'] == pytest.approx(1.9407, abs=1e-4)
    assert b['q_ef'] == pytest.approx(532.59, abs=.01)       # GEO5: σ = 532,59 kPa


def test_capacidade_com_phi_de_calculo_do_ec7():
    """Com o mesmo φd, o app (Vesic/Bowles) fica 3,3 % acima do EC7 (Rd = 545,22 kPa do GEO5): só
    Nγ = 2(Nq + 1)tg φ, sq = 1 + r·tg φ e sγ = 1 − 0,4r diferem; Nq, área efetiva, iq e iγ coincidem."""
    V, Hx, Hy, Mx, My = 1922., -57., 43., -135., 57.
    cap = bc.capacidade(2., 2., 2., bc.Solo(0., PHI_D, 17.5, 18., None, False, ''), V, Hx, Hy, Mx, My, 10.)
    ref = qult_ec7(PHI_D, 35., 17.5, cap.B_ef, cap.L_ef, V, Hy, hypot(Hx, Hy))
    assert ref == pytest.approx(545.22, abs=.01)
    assert cap.qult == pytest.approx(562.96, abs=.01)
    assert cap.qult/ref == pytest.approx(1.0325, abs=5e-4)


def test_nbr_reprova_a_sapata_minima_do_ec7(analise):
    ck = next(c for c in _caso(analise, 'L2S')['checks'] if c['verificacao'] == 'Capacidade de carga')
    assert ck['estado'] == 'Não atende'
    assert _caso(analise, 'L2S')['bearing']['FS'] == pytest.approx(2.02, abs=.01)   # < 3,00 (NBR 6122)


def test_flexao_e_minima(analise):
    arm = _caso(analise, 'L1D')['design']['armaduras']
    assert arm['inferior_x']['Md'] == pytest.approx(462.40, abs=.01)      # S1 do CEB-70, conferido à mão
    assert arm['inferior_y']['Md'] == pytest.approx(508.66, abs=.01)
    assert arm['inferior_x']['req'] == pytest.approx(30., abs=1e-6)       # 0,15 %·b·h (GEO5/EC2: 24,26 cm²)


def test_reaterro_sem_gama_informado_usa_o_do_solo():
    p = projeto_geo5(backfill=None)
    p['footing'].pop('backfill_gamma')
    W, _ = an._peso_reaterro(p, p['cases'][1])
    assert W == pytest.approx(17.5*3.75)
    assert an._gama_reaterro(p)[1] == 'γ do solo de apoio'


def test_eoed_convertido_e_coerencia_validada():
    assert young_de_edometrico(15.5, .3) == pytest.approx(11.5143, abs=1e-4)
    p = projeto_geo5()
    pj.validate(p)
    p['settlement']['layers'][0]['E'] = 15.5            # Eoed digitado como E: recusado
    with pytest.raises(ValueError, match='Eoed'):
        pj.validate(p)


def test_gama_reaterro_fora_do_intervalo():
    p = projeto_geo5(backfill=50.)
    with pytest.raises(ValueError, match='backfill_gamma'):
        pj.validate(p)
