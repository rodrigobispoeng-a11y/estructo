"""1.1.1 (item A3 da avaliação): recalque por adensamento primário, opcional por camada."""
import math

import pytest
from scipy import integrate

from estructo.fundacoes.sapatas.sapatacalc import settlement as stl
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.fundacoes.sapatas.sapatacalc.project import example, new_layer, validate


def _boussinesq_centro(B, L, q, z):
    """Δσz sob o centro, integrando a solução pontual de Boussinesq 3qz³/(2πR⁵) na área."""
    f = lambda y, x: 3*z**3/(2*math.pi*(x*x + y*y + z*z)**2.5)
    return q*integrate.dblquad(f, -B/2, B/2, -L/2, L/2)[0]


@pytest.mark.parametrize('B,L,z', [(2., 2., 1.), (2., 3., 2.5), (1., 4., .7)])
def test_acrescimo_de_tensao_contra_integracao_numerica(B, L, z):
    assert stl.acrescimo_centro(B, L, 100., z) == pytest.approx(_boussinesq_centro(B, L, 100., z), rel=1e-6)


def test_newmark_tabelado():
    assert stl.tensao_canto(1., 1.) == pytest.approx(.1752, abs=1e-4)      # tabela de Newmark
    assert stl.tensao_canto(1e6, 1e6) == pytest.approx(.25)


def test_uma_subcamada_a_mao():
    """Sapata 2 × 2 m, q = 100 kPa, Df = 1 m; argila de 2 a 4 m (γ = 16, Cc = 0,5, Cr = 0,05,
    e0 = 1,2, σ′vm = 70 kPa) sobre aterro γ = 18; sem N.A.; uma subcamada (centro a 3 m):
    σ′v0 = 18·2 + 16·1 = 52 kPa; Δσ a 2 m da base; σ′vf = 52 + Δσ > σ′vm:
    ρ = 2/(1 + 1,2)·[0,05·log(70/52) + 0,5·log(σ′vf/70)]."""
    camadas = [new_layer(0, 2, 10, .3, 'Aterro'),
               dict(new_layer(2, 4, 3, .4, 'Argila'), Cc=.5, Cr=.05, e0=1.2, sigma_p=70., gamma=16.)]
    r = stl.recalque_adensamento(2., 2., 100., camadas, 1., 18., None, espessura_sub=2.)
    ds = _boussinesq_centro(2., 2., 100., 2.)
    sf = 52 + ds
    esperado = 2/2.2*(.05*math.log10(70/52) + .5*math.log10(sf/70))*1000
    assert r['w'] == pytest.approx(esperado, rel=1e-6)
    # só recompressão quando σ′vf ≤ σ′vm
    r2 = stl.recalque_adensamento(2., 2., 10., camadas, 1., 18., None, espessura_sub=2.)
    ds2 = _boussinesq_centro(2., 2., 10., 2.)
    assert r2['w'] == pytest.approx(2/2.2*.05*math.log10((52 + ds2)/52)*1000, rel=1e-6)


def test_tensao_efetiva_com_nivel_dagua():
    camadas = [new_layer(0, 3, 10, .3), dict(new_layer(3, 6, 3, .4), gamma=16.)]
    # N.A. a 2 m: 18·2 + (18 − 10)·1 + (16 − 10)·1,5 = 53 kPa a 4,5 m
    assert stl.tensao_efetiva(4.5, camadas, 18., 2.) == pytest.approx(53.)


def test_verificacao_no_projeto_e_sem_parametros_nada_muda():
    p = example('Centrada')
    validate(p)
    base = analyze(p)
    assert not any('adensamento' in c['verificacao'] for r in base['results'] for c in r['checks'])
    p['settlement']['layers'] = [new_layer(0, 3, 20, .3, 'Areia'),
                                 dict(new_layer(3, 8, 3, .4, 'Argila'), Cc=.3, Cr=.03, e0=1., sigma_p=150.),
                                 new_layer(8, 15, 50, .3, 'Areia compacta')]
    validate(p)
    r = analyze(p)['results'][0]
    c = next(c for c in r['checks'] if c['verificacao'] == 'Recalque por adensamento (ELS)')
    ad = r['adensamento']
    assert ad['w_total'] == pytest.approx(r['settlement']['medio'] + ad['w'])
    assert c['estado'] == ('Atende' if ad['w_total'] <= 25 else 'Não atende')
    # o recalque elástico não muda com os parâmetros de adensamento
    for camada in p['settlement']['layers']:
        for k in ('Cc', 'Cr', 'e0', 'sigma_p'):
            camada.pop(k, None)
    r0 = analyze(p)['results'][0]
    assert r['settlement']['medio'] == pytest.approx(r0['settlement']['medio'])
    assert not any('adensamento' in c['verificacao'] for c in r0['checks'])


def test_validacao_exige_os_quatro_parametros():
    p = example('Centrada')
    p['settlement']['layers'][0]['Cc'] = .3
    with pytest.raises(ValueError, match='Cc, Cr, e0 e σ′vm'):
        validate(p)
